`timescale 1ps/1ps
module tb;
  reg clk=0,rst,flush,branch_flag_i; reg [5:0] stall; reg [31:0] new_pc,target;
  logic [31:0] pc_ref,pc_dut; logic ce_ref,ce_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst,.stall,.flush,.new_pc,.branch_flag_i,.branch_target_address_i(target),.pc(pc_ref),.ce(ce_ref));
  TopModule dut(.clk,.rst,.stall,.flush,.new_pc,.branch_flag_i,.branch_target_address_i(target),.pc(pc_dut),.ce(ce_dut));
  always @(posedge clk) begin #1; samples++; if(pc_dut!==pc_ref||ce_dut!==ce_ref) errors++; end
  initial begin
    rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;target=0;@(negedge clk);rst=0;
    for(i=0;i<1500;i++) begin
      @(negedge clk);
      if(i%300==0) begin rst=1; stall=0; flush=0; new_pc=0; branch_flag_i=0; target=0; end
      else if(i%300==1 || i%300==2) begin rst=0; stall=0; flush=0; new_pc=0; branch_flag_i=0; target=0; end
      else begin
        stall=$urandom&63; flush=($urandom%6)==0; new_pc=$urandom;
        branch_flag_i=($urandom%4)==0; target=$urandom;
      end
    end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
