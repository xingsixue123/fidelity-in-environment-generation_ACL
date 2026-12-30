`timescale 1ps/1ps
module tb;
logic clk=0,rst=1,we_i=0,is_in_delayslot_i=0;
logic [4:0] waddr_i=0,raddr_i=0; logic [31:0] data_i=0,excepttype_i=0,current_inst_addr_i=0;
logic [5:0] int_i=0;
logic [31:0] ref_data_o,ref_count_o,ref_compare_o,ref_status_o,ref_cause_o,ref_epc_o,ref_config_o,ref_prid_o;
logic [31:0] dut_data_o,dut_count_o,dut_compare_o,dut_status_o,dut_cause_o,dut_epc_o,dut_config_o,dut_prid_o;
logic ref_timer_int_o,dut_timer_int_o; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare;
logic [255:0] r,d;
begin
 r={ref_data_o,ref_count_o,ref_compare_o,ref_status_o,ref_cause_o,ref_epc_o,ref_config_o,ref_prid_o,ref_timer_int_o};
 d={dut_data_o,dut_count_o,dut_compare_o,dut_status_o,dut_cause_o,dut_epc_o,dut_config_o,dut_prid_o,dut_timer_int_o};
 if(!$isunknown(r)&&r!==d) begin if(!errors) $display("First mismatch we=%b waddr=%h raddr=%h data=%h except=%h",we_i,waddr_i,raddr_i,data_i,excepttype_i); errors++; end
 samples++;
end endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 repeat(5) @(posedge clk); rst<=0;
 repeat(3000) @(posedge clk) begin
  current_inst_addr_i<=$urandom; is_in_delayslot_i<=$urandom; raddr_i<=$urandom_range(0,31);
  if (($urandom&7)==0) begin
   we_i<=1; waddr_i<=($urandom&3)==0 ? 5'd9 : 5'd11 + $urandom_range(0,3); data_i<=$urandom; excepttype_i<=0;
  end else begin
   we_i<=0; data_i<=$urandom;
   case ($urandom_range(0,6)) 0:excepttype_i<=0;1:excepttype_i<=1;2:excepttype_i<=8;3:excepttype_i<='ha;4:excepttype_i<='hc;5:excepttype_i<='hd;default:excepttype_i<='he; endcase
  end
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(ref_data_o),.count_o(ref_count_o),.compare_o(ref_compare_o),.status_o(ref_status_o),.cause_o(ref_cause_o),.epc_o(ref_epc_o),.config_o(ref_config_o),.prid_o(ref_prid_o),.timer_int_o(ref_timer_int_o));
TopModule dut_i(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(dut_data_o),.count_o(dut_count_o),.compare_o(dut_compare_o),.status_o(dut_status_o),.cause_o(dut_cause_o),.epc_o(dut_epc_o),.config_o(dut_config_o),.prid_o(dut_prid_o),.timer_int_o(dut_timer_int_o));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
