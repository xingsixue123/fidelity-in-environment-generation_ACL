`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [1:0] wave_choice;
  wire [4:0] ref_wave, dut_wave;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, c;

  RefModule r(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(ref_wave));
  TopModule d(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(dut_wave));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_wave !== dut_wave) begin
          if (errors < 10) $display("MISMATCH at %0t: choice=%0d ref=%0d dut=%0d", $time, wave_choice, ref_wave, dut_wave);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; wave_choice = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (c = 0; c < 3; c = c + 1) begin
      @(posedge clk); wave_choice <= c[1:0];
      for (i = 0; i < 70; i = i + 1) @(posedge clk);
    end
    for (i = 0; i < 120; i = i + 1) begin
      @(posedge clk); wave_choice <= $urandom;
    end
    for (i = 0; i < 500; i = i + 1) begin
      if (i % 7 == 0) @(posedge clk);
      wave_choice <= $urandom;
      @(posedge clk);
    end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
