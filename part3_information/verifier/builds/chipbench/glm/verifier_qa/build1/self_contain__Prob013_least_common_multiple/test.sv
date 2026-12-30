`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,vld_in; reg [7:0] A,B; logic [15:0] lcm_ref,lcm_dut; logic [7:0] gcd_ref,gcd_dut; logic v_ref,v_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.A,.B,.vld_in,.lcm_out(lcm_ref),.mcd_out(gcd_ref),.vld_out(v_ref));
  TopModule dut(.clk,.rst_n,.A,.B,.vld_in,.lcm_out(lcm_dut),.mcd_out(gcd_dut),.vld_out(v_dut));
  always @(posedge clk) begin
    #1; samples++;
    if(v_dut!==v_ref) errors++;
    if(v_ref && (lcm_dut!==lcm_ref || gcd_dut!==gcd_ref)) errors++;
  end
  initial begin
    rst_n=0;A=0;B=0;vld_in=0;#3;samples++;if(v_dut!==v_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<200;i++) begin
      @(negedge clk); A=$urandom&255; B=$urandom&255; vld_in=(i%3==0); if(i==7) begin A=255;B=1;vld_in=1; end
      if(i==10) begin A=0;B=12;vld_in=1; end
    end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
