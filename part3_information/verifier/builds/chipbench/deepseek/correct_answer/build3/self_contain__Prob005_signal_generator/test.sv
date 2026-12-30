`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg [1:0] wave_choice;
  wire [4:0] wave_ref;
  wire [4:0] wave_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [4:0] ref_vec = {wave_ref};
  wire [4:0] dut_vec = {wave_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst_n = 0;
    wave_choice = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    wave_choice <= 0; repeat (40) @(posedge clk);
    wave_choice <= 1; repeat (60) @(posedge clk);
    wave_choice <= 2; repeat (60) @(posedge clk);

    for (i = 0; i < 900; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst_n = 0; #1; check; #2; rst_n = 1;
      end
      @(posedge clk);
      wave_choice <= (($urandom % 8) == 0) ? $urandom : wave_choice;
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
