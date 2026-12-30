`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  always #5 clk_in = ~clk_in;

  reg rst;
  wire clk_out_ref;
  wire clk_out_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [0:0] ref_vec = {clk_out_ref};
  wire [0:0] dut_vec = {clk_out_dut};

  RefModule r (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
  TopModule d (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));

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

  always @(posedge clk_in) begin #1; check; end

  initial begin
    clk_in = 0;
    rst = 0;
    rst = 0;
    #22;
    rst = 1;
    checking = 1;
    @(posedge clk_in);
    for (i = 0; i < 400; i = i + 1) begin
      if (i > 0 && (i % 200) == 0) begin
        @(negedge clk_in); rst = 0; #1; check; #2; rst = 1;
      end
      @(posedge clk_in);
    end
    @(posedge clk_in); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
