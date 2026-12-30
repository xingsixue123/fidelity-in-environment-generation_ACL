`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  always #5 clk_in = ~clk_in;
  reg rst;
  wire ref_out, dut_out;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.rst(rst), .clk_in(clk_in), .clk_out7(ref_out));
  TopModule d(.rst(rst), .clk_in(clk_in), .clk_out7(dut_out));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_out !== dut_out) begin
          if (errors < 10) $display("MISMATCH at %0t: ref=%b dut=%b", $time, ref_out, dut_out);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk_in) begin #1; chk; end
  always @(negedge clk_in) begin #1; chk; end

  initial begin
    rst = 0;
    repeat (3) @(posedge clk_in);
    rst <= 1;
    @(posedge clk_in); check_en = 1;
    for (i = 0; i < 100; i = i + 1) @(posedge clk_in);
    rst <= 0;
    repeat (3) @(posedge clk_in);
    rst <= 1;
    for (i = 0; i < 100; i = i + 1) @(posedge clk_in);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
