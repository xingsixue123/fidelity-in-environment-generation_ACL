`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
  wire [63:0] result_o_r,result_o_d; wire ready_o_r,ready_o_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_r),.ready_o(ready_o_r));
  TopModule d(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_d),.ready_o(ready_o_d));
  task check; begin #1; samples=samples+1;
    if({result_o_r,ready_o_r}!=={result_o_d,ready_o_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t start=%b annul=%b ref=%h/%b dut=%h/%b",$time,start_i,annul_i,result_o_r,ready_o_r,result_o_d,ready_o_d); end
  end endtask
  always @(posedge clk) check;

  task automatic run_div;
    input sgn;
    input [31:0] aa,bb;
    integer guard;
    begin
      @(negedge clk); signed_div_i=sgn; opdata1_i=aa; opdata2_i=bb; start_i=1; annul_i=0;
      guard=0;
      while(!ready_o_r && guard<200) begin @(posedge clk); guard=guard+1; end
      @(negedge clk); start_i=0;
      repeat(3) @(negedge clk);
    end
  endtask

  initial begin
    rst=1; signed_div_i=0; opdata1_i=0; opdata2_i=0; start_i=0; annul_i=0;
    repeat(3) @(negedge clk);
    @(negedge clk); rst=0;
    repeat(3) @(negedge clk);
    run_div(0, 32'd100, 32'd7);
    run_div(0, 32'd0, 32'd5);
    run_div(0, 32'd5, 32'd0);
    run_div(0, 32'hFFFFFFFF, 32'd2);
    run_div(1, -32'sd100, 32'sd7);
    run_div(1, 32'sd100, -32'sd7);
    run_div(1, -32'sd100, -32'sd7);
    run_div(1, 32'sh80000000, 32'shFFFFFFFF);
    run_div(1, 32'sd1, 32'sd0);
    for(k=0;k<12;k=k+1) run_div($urandom, $urandom, $urandom);

    // Deassert start before completion.
    @(negedge clk); signed_div_i=0; opdata1_i=32'd123; opdata2_i=32'd4; start_i=1; annul_i=0;
    repeat(10) @(negedge clk);
    start_i=0;
    repeat(35) @(negedge clk);

    // Cancel an in-flight division.
    @(negedge clk); start_i=1; opdata1_i=32'd200; opdata2_i=32'd9;
    repeat(6) @(negedge clk);
    annul_i=1; start_i=0;
    @(negedge clk); annul_i=0;
    repeat(40) @(negedge clk);

    @(negedge clk); rst=1; start_i=0; repeat(3) @(negedge clk);
    @(negedge clk); rst=0; repeat(5) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
