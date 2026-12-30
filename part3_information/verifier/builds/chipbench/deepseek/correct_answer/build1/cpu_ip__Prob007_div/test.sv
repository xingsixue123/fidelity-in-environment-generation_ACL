`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst;
  reg signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg start_i;
  reg annul_i;
  wire [63:0] result_o_ref;
  wire [63:0] result_o_dut;
  wire ready_o_ref;
  wire ready_o_dut;
    integer i, k;
    reg [31:0] aa, bb;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({result_o_ref,ready_o_ref} !== {result_o_dut,ready_o_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
  TopModule dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
  initial begin
    rst = 1'b1;
    signed_div_i = 1'b0;
    opdata1_i = 32'd0;
    opdata2_i = 32'd0;
    start_i = 1'b0;
    annul_i = 1'b0;
    rst=1; signed_div_i=0; opdata1_i=0; opdata2_i=0; start_i=0; annul_i=0;
    @(negedge clk);
    @(negedge clk);
    #1 check;
    rst=0;
    #1 check;
    for (i=0;i<18;i=i+1) begin
      @(negedge clk);
      case (i)
        0: begin aa=32'd100; bb=32'd7; signed_div_i=0; end
        1: begin aa=32'd0; bb=32'd5; signed_div_i=0; end
        2: begin aa=32'd5; bb=32'd0; signed_div_i=0; end
        3: begin aa=32'hffffffff; bb=32'd1; signed_div_i=1; end
        4: begin aa=32'hffffff9c; bb=32'd7; signed_div_i=1; end
        5: begin aa=32'd100; bb=32'hfffffff9; signed_div_i=1; end
        6: begin aa=32'hffffff9c; bb=32'hfffffff9; signed_div_i=1; end
        7: begin aa=32'h80000000; bb=32'hffffffff; signed_div_i=1; end
        8: begin aa=32'h7fffffff; bb=32'h00000001; signed_div_i=1; end
        default: begin aa=$urandom; bb=$urandom; if (bb==0) bb=32'd1; signed_div_i=$urandom; end
      endcase
      opdata1_i=aa; opdata2_i=bb; annul_i=0; start_i=1;
      #1 check;
      repeat(44) begin @(negedge clk); #1 check; end
      start_i=0;
      repeat(3) begin @(negedge clk); #1 check; end
    end
    // annul in the middle of a division
    @(negedge clk); signed_div_i=0; opdata1_i=32'd1000; opdata2_i=32'd3; start_i=1; annul_i=0; #1 check;
    repeat(10) begin @(negedge clk); #1 check; end
    annul_i=1; #1 check;
    @(negedge clk); #1 check;
    annul_i=0; start_i=0; #1 check;
    repeat(5) begin @(negedge clk); #1 check; end
    // discard result by dropping start before it is ready
    @(negedge clk); opdata1_i=32'd123; opdata2_i=32'd5; signed_div_i=0; start_i=1; #1 check;
    repeat(30) begin @(negedge clk); #1 check; end
    start_i=0; #1 check;
    repeat(5) begin @(negedge clk); #1 check; end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #2000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
