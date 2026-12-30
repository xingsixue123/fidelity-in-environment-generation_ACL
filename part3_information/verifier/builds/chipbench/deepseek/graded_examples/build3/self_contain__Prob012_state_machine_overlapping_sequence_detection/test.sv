`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, data;
  wire ref_flag, dut_flag;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;
  reg [7:0] pat;

  RefModule r(.clk(clk), .rst(rst), .data(data), .flag(ref_flag));
  TopModule d(.clk(clk), .rst(rst), .data(data), .flag(dut_flag));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_flag !== dut_flag) begin
          if (errors < 10) $display("MISMATCH at %0t: data=%b ref=%b dut=%b", $time, data, ref_flag, dut_flag);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst = 0; data = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst <= 1;
    @(posedge clk); check_en = 1;
    pat = 8'b1011_0111;
    for (i = 7; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
    repeat (4) @(posedge clk);
    for (i = 0; i < 600; i = i + 1) begin @(posedge clk); data <= $urandom; end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
