`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, signed_div_i, start_i, annul_i;
  reg [31:0] opdata1_i, opdata2_i;
  wire [63:0] ref_result, dut_result;
  wire ref_ready, dut_ready;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, guard;

  RefModule r(.clk(clk), .rst(rst), .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
    .result_o(ref_result), .ready_o(ref_ready));
  TopModule d(.clk(clk), .rst(rst), .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
    .result_o(dut_result), .ready_o(dut_ready));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_ready !== dut_ready || ref_result !== dut_result) begin
          if (errors < 10) $display("MISMATCH at %0t: s=%b a=%h b=%h st=%b an=%b ref=%b/%h dut=%b/%h",
            $time, signed_div_i, opdata1_i, opdata2_i, start_i, annul_i,
            ref_ready, ref_result, dut_ready, dut_result);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  task automatic divide(input s, input [31:0] a, input [31:0] b);
    begin
      @(posedge clk); signed_div_i <= s; opdata1_i <= a; opdata2_i <= b;
      start_i <= 1; annul_i <= 0;
      guard = 0;
      while (!ref_ready && guard < 200) begin
        @(posedge clk); #2; guard = guard + 1;
      end
      repeat (4) @(posedge clk);
      @(posedge clk); start_i <= 0;
      @(posedge clk);
      repeat (2) @(posedge clk);
    end
  endtask

  initial begin
    rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
    repeat (3) @(posedge clk);
    check_en = 1;
    @(posedge clk); rst <= 0;
    repeat (2) @(posedge clk);
    divide(0, 32'd100, 32'd7);
    divide(0, 32'd65535, 32'd7);
    divide(0, 32'd123456, 32'd1);
    divide(0, 32'd0, 32'd5);
    divide(0, 32'd5, 32'd0);
    divide(1, 32'd100, 32'd7);
    divide(1, -32'sd100, 32'd7);
    divide(1, 32'd100, -32'sd7);
    divide(1, -32'sd100, -32'sd7);
    divide(1, -32'sd100, 32'd9);
    divide(1, 32'd0, -32'sd3);
    // Annul an in-progress division
    @(posedge clk); signed_div_i <= 0; opdata1_i <= 32'd1000; opdata2_i <= 32'd3;
    start_i <= 1; annul_i <= 0;
    repeat (6) @(posedge clk);
    annul_i <= 1;
    @(posedge clk); annul_i <= 0; start_i <= 0;
    repeat (5) @(posedge clk);
    // Drop start before the result is ready; it must be discarded
    @(posedge clk); signed_div_i <= 0; opdata1_i <= 32'd999; opdata2_i <= 32'd7;
    start_i <= 1; annul_i <= 0;
    repeat (5) @(posedge clk);
    start_i <= 0;
    repeat (50) @(posedge clk);
    // Random divisions
    for (i = 0; i < 12; i = i + 1) begin
      divide($urandom, ($urandom % 10000), (i % 4 == 0) ? 32'd0 : ($urandom % 1000 + 1));
    end
    repeat (10) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
