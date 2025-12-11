## Functions for creating multi-class training data from 
##   a map geotiff image and the polygon layer of its annotations

#imports
import rasterio 
import geopandas as gpd
from rasterio import features
from numpy import uint16
import numpy as np
from patchify import patchify
import os
from PIL import Image

########### funciton parameters:
classes = ["quarry", "deciduous", "conifer", "pond", "river", "house", "furze", "orchard", None]
polygons_name = "recovery wootton annotations.shp"
map_name = "Wootton_Courtney (cropped).tif"
###########

# turn classes into a dictionary
values = list(range(1, len(classes)+1))
classes_dict = {k:v for (k, v) in zip(classes, values)}
print(f"land cover key: {classes_dict}")
print("classes are 1-indexed so background it always 0")


input_map = "result_test.tif"
mask_output_dir = "mask_patches"
image_output_dir = "image_patches"
patch_size = 256

################ FUNCTIONS IN THIS MODULE ###############################
# - multiclass_vec_to_raster
# - patchify_mask
# - patchify_map
# - display_rand_patches
# - merge_new_training_data      - NOT WRITTEN YET
# - make_test_subset             - change input from fixed value to ratio of total patches  
# - balance_classes              - NOT WRITTEN YET
#########################################################################

#####################################################################################################################

def multiclass_vec_to_ras(polygons_name, map_name):
    '''
    rasterise the polygon file of annotated training data mask .
    '''
    
    polygons = gpd.read_file(polygons_name)
    print(f"vector file crs: {polygons.crs}")
    #geom = [shapes for shapes in polygons.geometry]   <------ REMOVE THIS IF I AM USING GEOM_DICT INSTEAD
    map = rasterio.open(map_name)
    print(f"raster map image crs:{map.crs}")
    
    assert polygons.crs == map.crs, "polygons and map image have different coordinate systems"

    # check for missing land cover type in user-input class list ('classes')
    missing_lc = polygons[~polygons['land_cover'].isin(classes_dict.keys())]['land_cover'].unique()
    assert len(missing_lc) == 0, f"Add these land cover types to 'classes' and retry: {list(missing_lc)}"

    # use dictionary classes_dict to lookup iteams in polygons.land_cover and add these to polygons.land_cover_values (a new column)
    polygons['land_cover_values'] = polygons['land_cover'].map(classes_dict)

    #rasterize polygons gdf into a single geotiff with unqiue identifiers based on land_cover_values 
    geom_tuple = [(geom, value) for geom, value in zip(polygons.geometry, polygons['land_cover_values'])]
    
    rasterised = features.rasterize(geom_tuple,
                                    out_shape = map.shape,
                                    transform = map.transform,
                                    fill = 0,
                                    out = None,
                                    all_touched = False,
                                    dtype = uint16)

    #save resulting raster
    output_file = "result_test.tif"
    with rasterio.open(
            output_file, "w",
            driver = "GTiff",
            crs = map.crs,
            transform = map.transform,
            dtype = rasterio.uint16,
            count = 1,
            width = map.width,
            height = map.height) as dst:
        dst.write(rasterised, indexes = 1)
    print(f"resulting raster saved as {output_file}")

    # Print unique values to verify
    mask_raster = rasterio.open("result_test.tif")
    unique_vals = np.unique(result.read(1))
    assert len(unique_vals) > 2, f"Only {len(unique_vals)} classes detected: {unique_vals}"


#multiclass_vec_to_ras(polygons_name, map_name)

#####################################################################################################################

def patchify_mask(input_map, mask_output_dir, patch_size):
    '''
    patchify multi-class raster mask of vectorised data into PNG. 
    '''

    os.makedirs(mask_output_dir, exist_ok=True)
    
    with rasterio.open(input_map) as mask_to_patchify:
        mask = mask_to_patchify.read(1)
        mask_dtype = mask.dtype
    height, width = mask.shape

    #calculate and add padding
    padding_height = (patch_size - height % patch_size) % patch_size
    padding_width = (patch_size - width % patch_size) % patch_size

    print(f"Padding applied: height={padding_height}, width={padding_width}")
    
    padded_mask = np.pad(mask, ((0, padding_height), (0, padding_width)), 
                     mode='constant', constant_values=0)

    print(f"size before padding:{mask.shape}")
    print(f"size after padding:{padded_mask.shape}")

    #compute classes 
    num_classes = int(padded_mask.max()) + 1

    #create patches
    mask_patches = patchify(padded_mask, (patch_size, patch_size), step = patch_size)
    print(mask_patches.shape)
    count = 0
    for i in range(mask_patches.shape[0]):
        for j in range(mask_patches.shape[1]):
            patch = mask_patches[i,j,:,:]

            # Saving patches as PNG
            patch_img = Image.fromarray(patch.astype(np.uint8))
            patch_filename = f"{map_name}_{i}_{j}.png"
            patch_img.save(os.path.join(mask_output_dir, patch_filename))

            count += 1
    print(f"Saved {count} patches to {mask_output_dir}")

#patchify_mask(input_map, mask_output_dir, patch_size)

#####################################################################################################################


def patchify_map(map_name, image_output_dir, patch_size):
    '''
    Patchify tithe map images as black & white PNGs
    '''
    
    os.makedirs(image_output_dir, exist_ok=True)
    
    with rasterio.open(map_name) as image_to_patchify:
        image = image_to_patchify.read()

    rgb = image[:3]
    greyscale = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    greyscale = greyscale.astype(np.uint8)
    
    height, width = greyscale.shape

    padding_height = (patch_size - height % patch_size) % patch_size
    padding_width = (patch_size - width % patch_size) % patch_size

    print(f"Padding applied: height={padding_height}, width={padding_width}")
    
    padded_map = np.pad(greyscale, ((0, padding_height), (0, padding_width)), 
                       mode='constant', constant_values=0)

    print(f"Size before padding: {greyscale.shape}")
    print(f"Size after padding: {padded_map.shape}")

    #create patches
    map_patches = patchify(padded_map, (patch_size, patch_size), step=patch_size)
    print(f"Patch array shape: {map_patches.shape}")

    count = 0
    for i in range(map_patches.shape[0]):
        for j in range(map_patches.shape[1]):
            patch = map_patches[i, j, :, :]

            # Save as grayscale PNG
            patch_img = Image.fromarray(patch)
            patch_filename = f"{map_name}_{i}_{j}.png"
            patch_img.save(os.path.join(image_output_dir, patch_filename))

            count += 1
            
    print(f"Saved {count} grayscale patches to {image_output_dir}")
    


#patchify_map(map_name, image_output_dir, patch_size)


#####################################################################################################################

def display_rand_patches(mask_output_dir):
    '''
    FIX THIS FUNCITON SO THAT IT DISPLAYS 3 ALTERNATING ROWS OF IMAGE PATCHES AND MASK PATCHES 
    '''

    import matplotlib.pyplot as plt

    # Get all patch files and select 20 random ones
    patch_files = [f for f in os.listdir(mask_output_dir) if f.endswith('.png')]
    selected_files = np.random.choice(patch_files, 20, replace=False)

    # Create visualization
    fig, axes = plt.subplots(2, 10, figsize=(20, 4))

    for idx, filename in enumerate(selected_files):
        i, j = idx // 10, idx % 10
        
        # Load patch
        patch_path = os.path.join(mask_output_dir, filename)
        patch = np.array(Image.open(patch_path))
        
        # Visualize with distinct colors
        axes[i,j].imshow(patch, cmap='tab10', vmin=0, vmax=9)
        axes[i,j].axis('off')
        axes[i,j].set_title(f'{filename}')

    plt.tight_layout()
    plt.show()

#display_rand_patches(mask_output_dir)

#####################################################################################################################

#def merge_new_training_data():

#####################################################################################################################

def make_test_subset(num_of_val_patches):
    
    test_mask_dir = [f for f in os.listdir('test_patches/image_patches/') if os.path.isfile(os.path.join('test_patches/image_patches/', f))]
    if len(test_mask_dir) <= num_of_val_patches:
        os.makedirs("test_patches", exist_ok=True)
        os.makedirs("test_patches/image_patches", exist_ok=True)
        os.makedirs("test_patches/mask_patches", exist_ok=True)

        image_patch_files = [f for f in os.listdir('image_patches/') if os.path.isfile(os.path.join('image_patches/', f))]
        mask_patch_files = [f for f in os.listdir('mask_patches/') if os.path.isfile(os.path.join('mask_patches/', f))]
        assert len(image_patch_files) == len(mask_patch_files), print("image and mask patch numbers do not align!")

        matching_files = [f for f in image_patch_files if f in mask_patch_files]

        import random
        selected_files = random.sample(matching_files, num_of_val_patches)

        import shutil
        for f in selected_files:
            shutil.move(os.path.join('image_patches/', f), os.path.join('test_patches/image_patches', f))
            shutil.move(os.path.join('mask_patches/', f), os.path.join('test_patches/mask_patches', f))
        print(f"{num_of_val_patches} image and mask patches moved to test_patches folders")
    else: 
        print(f"there are already {len(test_mask_dir)} files in the test_patches folder")

make_test_subset(60)

#####################################################################################################################

#def balance_classes(): 

#####################################################################################################################


#####################################################################################################################
