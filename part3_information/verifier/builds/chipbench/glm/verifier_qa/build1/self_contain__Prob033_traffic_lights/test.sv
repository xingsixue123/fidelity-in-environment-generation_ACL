`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,pass_request; logic [7:0] ck_ref,ck_dut; logic r_ref,r_dut,y_ref,y_dut,g_ref,g_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.pass_request,.clock(ck_ref),.red(r_ref),.yellow(y_ref),.green(g_ref));
  TopModule dut(.clk,.rst_n,.pass_request,.clock(ck_dut),.red(r_dut),.yellow(y_dut),.green(g_dut));
  always @(posedge clk) begin #1; samples++; if(ck_dut!==ck_ref||r_dut!==r_ref||y_dut!==y_ref||g_dut!==g_ref) errors++; end
  initial begin rst_n=0;pass_request=0;#3;samples++;if(ck_dut!==ck_ref||r_dut!==r_ref||y_dut!==y_ref||g_dut!==g_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<200;i++) begin @(negedge clk); pass_request=($urandom%10==0); end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
