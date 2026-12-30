# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

from __future__ import annotations
import gzip
import logging
import math
import string
from typing import Any
import numpy as np
from tasklib.base import register_task, Task

@register_task('gzip_compression')
class GzipCompression(Task):
    """
    GzipCompression Task:

    Compress binary data (generated using a Zipfian distribution of words)
    using the gzip algorithm with mtime set to 0 for deterministic output.
    The difficulty scales with the size of the input data.
    """
    DEFAULT_PLAINTEXT_MULTIPLIER = 2048
    VOCABULARY_SIZE = 1000
    ZIPF_PARAMETER_A = 1.2
    DEFAULT_PLAINTEXT_MULTIPLIER = 2048
    PERLIN_RES = (4, 4)
    PERLIN_OCTAVES = 4
    PERLIN_PERSISTENCE = 0.5
    PERLIN_LACUNARITY = 2
    VOCABULARY_SIZE = 10000
    ZIPF_PARAMETER_A = 1.2
    WORD_LENGTH = 6
    INJECT_RANDOM_WORD_INTERVAL = 100

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def _generate_random_word(self, rng: np.random.Generator, length: int) -> str:
        """Generates a random word of specified length using lowercase letters."""
        letters = string.ascii_lowercase
        return ''.join(rng.choice(list(letters), size=length))

    def _interpolant(self, t):
        return np.power(t, 3) * (t * (t * 6 - 15) + 10)

    def _generate_perlin_noise_2d(self, rng: np.random.Generator, shape, res, tileable=(False, False)):
        """Generate a 2D numpy array of perlin noise."""
        delta = (res[0] / shape[0], res[1] / shape[1])
        d = (shape[0] // res[0], shape[1] // res[1])
        grid = np.mgrid[0:res[0]:delta[0], 0:res[1]:delta[1]].transpose(1, 2, 0) % 1
        angles = 2 * np.pi * rng.random((res[0] + 1, res[1] + 1))
        gradients = np.dstack((np.cos(angles), np.sin(angles)))
        if tileable[0]:
            gradients[-1, :] = gradients[0, :]
        if tileable[1]:
            gradients[:, -1] = gradients[:, 0]
        gradients = gradients.repeat(d[0], 0).repeat(d[1], 1)
        g00 = gradients[:-d[0], :-d[1]]
        g10 = gradients[d[0]:, :-d[1]]
        g01 = gradients[:-d[0], d[1]:]
        g11 = gradients[d[0]:, d[1]:]
        n00 = np.sum(np.dstack((grid[:, :, 0], grid[:, :, 1])) * g00, 2)
        n10 = np.sum(np.dstack((grid[:, :, 0] - 1, grid[:, :, 1])) * g10, 2)
        n01 = np.sum(np.dstack((grid[:, :, 0], grid[:, :, 1] - 1)) * g01, 2)
        n11 = np.sum(np.dstack((grid[:, :, 0] - 1, grid[:, :, 1] - 1)) * g11, 2)
        t = self._interpolant(grid)
        n0 = n00 * (1 - t[:, :, 0]) + t[:, :, 0] * n10
        n1 = n01 * (1 - t[:, :, 0]) + t[:, :, 0] * n11
        return np.sqrt(2) * ((1 - t[:, :, 1]) * n0 + t[:, :, 1] * n1)

    def _generate_fractal_noise_2d(self, rng: np.random.Generator, shape, res, octaves=1, persistence=0.5, lacunarity=2, tileable=(False, False)):
        """Generate a 2D numpy array of fractal noise."""
        noise = np.zeros(shape)
        frequency = 1
        amplitude = 1
        for _ in range(octaves):
            current_res = (int(frequency * res[0]), int(frequency * res[1]))
            noise += amplitude * self._generate_perlin_noise_2d(rng, shape, current_res, tileable)
            frequency *= lacunarity
            amplitude *= persistence
        max_abs_noise = np.max(np.abs(noise))
        if max_abs_noise > 1e-06:
            noise /= max_abs_noise
        return noise

    def _generate_image_like_data(self, rng: np.random.Generator, target_size: int) -> bytes:
        """Generates byte data using Perlin noise."""
        if target_size <= 0:
            return b''
        width = max(1, int(math.sqrt(target_size)))
        height = max(1, math.ceil(target_size / width))
        factor_x = int(self.PERLIN_LACUNARITY ** (self.PERLIN_OCTAVES - 1) * self.PERLIN_RES[0])
        factor_y = int(self.PERLIN_LACUNARITY ** (self.PERLIN_OCTAVES - 1) * self.PERLIN_RES[1])
        factor_x = max(1, factor_x)
        factor_y = max(1, factor_y)
        height_adj = max(factor_y, math.ceil(height / factor_y) * factor_y)
        width_adj = max(factor_x, math.ceil(width / factor_x) * factor_x)
        shape = (height_adj, width_adj)
        logging.debug(f'Generating Perlin noise with adjusted shape: {shape}')
        noise = self._generate_fractal_noise_2d(rng=rng, shape=shape, res=self.PERLIN_RES, octaves=self.PERLIN_OCTAVES, persistence=self.PERLIN_PERSISTENCE, lacunarity=self.PERLIN_LACUNARITY, tileable=(False, False))
        scaled_noise = (noise + 1) * 0.5 * 255
        byte_array = np.clip(np.round(scaled_noise), 0, 255).astype(np.uint8)
        all_bytes = byte_array.tobytes()
        return all_bytes[:target_size]

    def _generate_text_like_data(self, rng: np.random.Generator, target_size: int) -> bytes:
        """Generates text data using random words and Zipf distribution."""
        if target_size <= 0:
            return b''
        vocabulary = [self._generate_random_word(rng, self.WORD_LENGTH) for _ in range(self.VOCABULARY_SIZE)]
        vocab_bytes = [word.encode('utf-8') for word in vocabulary]
        space_byte = b' '
        generated_words = []
        current_byte_length = 0
        word_count = 0
        progress_made_in_last_iteration = True
        while current_byte_length < target_size and progress_made_in_last_iteration:
            progress_made_in_last_iteration = False
            remaining_size = target_size - current_byte_length
            batch_estimate = max(1, math.ceil(remaining_size / (self.WORD_LENGTH + 1)))
            word_indices_batch = rng.zipf(self.ZIPF_PARAMETER_A, size=batch_estimate)
            word_indices_batch = np.clip(word_indices_batch, 1, self.VOCABULARY_SIZE) - 1
            for idx in word_indices_batch:
                if word_count > 0 and word_count % self.INJECT_RANDOM_WORD_INTERVAL == 0:
                    random_word_str = self._generate_random_word(rng, self.WORD_LENGTH)
                    random_word_byte = random_word_str.encode('utf-8')
                    added_length_random = len(random_word_byte) + (1 if generated_words else 0)
                    if current_byte_length + added_length_random <= target_size:
                        generated_words.append(random_word_byte)
                        current_byte_length += added_length_random
                        progress_made_in_last_iteration = True
                    else:
                        break
                if current_byte_length >= target_size:
                    break
                word_byte = vocab_bytes[idx]
                added_length_vocab = len(word_byte) + (1 if generated_words else 0)
                if current_byte_length + added_length_vocab <= target_size:
                    generated_words.append(word_byte)
                    current_byte_length += added_length_vocab
                    word_count += 1
                    progress_made_in_last_iteration = True
                else:
                    break
            if not generated_words and target_size <= 0:
                break
        return space_byte.join(generated_words)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generate binary data for the gzip compression task, combining image-like
        and text-like data characteristics.

        Approximately half the data has spatial correlation (image-like), and
        the other half consists of random words sampled via Zipf distribution
        with periodic random word injection (text-like).

        Args:
            n (int): Scaling parameter, determines the target plaintext size.
            random_seed (int): Seed for reproducibility.

        Returns:
            dict: A dictionary containing the problem parameters (plaintext).
        """
        target_plaintext_size = max(0, n * self.DEFAULT_PLAINTEXT_MULTIPLIER)
        logging.debug(f'Generating Gzip compression problem (mixed data) with n={n} (target_plaintext_size={target_plaintext_size}), random_seed={random_seed}')
        if target_plaintext_size == 0:
            logging.debug('Target size is 0, returning empty bytes.')
            return {'plaintext': b''}
        rng = np.random.default_rng(random_seed)
        image_target_size = target_plaintext_size // 2
        text_target_size = target_plaintext_size - image_target_size
        logging.debug(f'Target sizes: Image-like={image_target_size}, Text-like={text_target_size}')
        image_bytes = self._generate_image_like_data(rng, image_target_size)
        logging.debug(f'Generated image-like data size: {len(image_bytes)} bytes')
        text_bytes = self._generate_text_like_data(rng, text_target_size)
        logging.debug(f'Generated text-like data size: {len(text_bytes)} bytes')
        plaintext_bytes = image_bytes + text_bytes
        logging.debug(f'Generated final combined plaintext size: {len(plaintext_bytes)} bytes')
        return {'plaintext': plaintext_bytes}

    def solve(self, problem: dict[str, Any]) -> dict[str, bytes]:
        """
        Compress the plaintext using the gzip algorithm with mtime=0.

        Args:
            problem (dict): The problem dictionary generated by `generate_problem`.

        Returns:
            dict: A dictionary containing 'compressed_data'.
        """
        plaintext = problem['plaintext']
        try:
            compressed_data = gzip.compress(plaintext, compresslevel=9, mtime=0)
            return {'compressed_data': compressed_data}
        except Exception as e:
            logging.error(f'Error during gzip compression in solve: {e}')
            raise
