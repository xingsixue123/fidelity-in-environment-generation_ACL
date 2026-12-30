`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  always #5 clk_in = ~clk_in;

  reg rst;
  wire clk_out7_ref;
  wire clk_out7_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [0:0] ref_vec = {clk_out7_ref};
  wire [0:0] dut_vec = {clk_out7_dut};

  RefModule r (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
  TopModule d (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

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
  always @(negedge clk_in) begin #1; check; end

  initial begin
    rst = 0; #22; rst = 1; checking = 1;
    repeat (160) @(posedge clk_in);
    @(negedge clk_in); rst = 0; #1; check; #2; rst = 1;
    repeat (40) @(posedge clk_in);
    checking = 0; $finish;
  end


  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
