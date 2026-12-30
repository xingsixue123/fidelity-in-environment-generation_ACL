`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, data, data_valid;
  wire ref_match, dut_match;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, j;
  reg [3:0] pat;

  RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(ref_match));
  TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(dut_match));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_match !== dut_match) begin
          if (errors < 10) $display("MISMATCH at %0t: data=%b valid=%b ref=%b dut=%b",
                                    $time, data, data_valid, ref_match, dut_match);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; data = 0; data_valid = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (j = 0; j < 6; j = j + 1) begin
      if (j == 0) pat = 4'b0110;
      else if (j == 1) pat = 4'b0111;
      else if (j == 2) pat = 4'b1110;
      else pat = $urandom;
      for (i = 3; i >= 0; i = i - 1) begin
        @(posedge clk); data <= pat[i]; data_valid <= (j != 5);
      end
    end
    for (i = 0; i < 600; i = i + 1) begin
      @(posedge clk); data <= $urandom; data_valid <= $urandom;
    end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
