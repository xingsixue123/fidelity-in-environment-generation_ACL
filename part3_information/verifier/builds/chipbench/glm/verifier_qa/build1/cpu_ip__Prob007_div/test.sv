`timescale 1ps/1ps
module tb;
  reg clk=0,rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
  logic [63:0] result_ref,result_dut; logic ready_ref,ready_dut;
  integer errors=0,samples=0,i,j;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst,.signed_div_i,.opdata1_i,.opdata2_i,.start_i,.annul_i,.result_o(result_ref),.ready_o(ready_ref));
  TopModule dut(.clk,.rst,.signed_div_i,.opdata1_i,.opdata2_i,.start_i,.annul_i,.result_o(result_dut),.ready_o(ready_dut));
  always @(posedge clk) begin #1; samples++; if(result_dut!==result_ref||ready_dut!==ready_ref) errors++; end
  task request(input signed_mode,input [31:0] a,input [31:0] b,input hold,input annul_cycle);
    begin
      @(negedge clk); signed_div_i=signed_mode; opdata1_i=a; opdata2_i=b; start_i=1; annul_i=0;
      for(j=0;j<35;j++) begin
        @(negedge clk);
        if(j==annul_cycle) begin annul_i=1; end else annul_i=0;
        if(j>annul_cycle) start_i=hold;
      end
      @(negedge clk); start_i=0; annul_i=0;
    end
  endtask
  initial begin
    rst=1;signed_div_i=0;opdata1_i=0;opdata2_i=0;start_i=0;annul_i=0;@(negedge clk);rst=0;
    request(0,100,7,1,99); request(1,-100,7,1,99); request(0,7,100,1,99); request(0,100,0,1,99);
    request(1,-2147483648,3,1,99); request(0,4294967295,255,0,99); request(0,100,7,1,5);
    for(i=0;i<20;i++) begin
      @(negedge clk); opdata1_i=$urandom; opdata2_i=$urandom; signed_div_i=$urandom&1;
      start_i=1;
      for(j=0;j<35;j++) begin
        @(negedge clk);
        if(j>0) begin opdata1_i=$urandom; opdata2_i=$urandom; signed_div_i=$urandom&1; end
        start_i=(j<20)?1:($urandom&1);
      end
      start_i=0;
    end
    #2 $finish; end
  initial begin #500000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
