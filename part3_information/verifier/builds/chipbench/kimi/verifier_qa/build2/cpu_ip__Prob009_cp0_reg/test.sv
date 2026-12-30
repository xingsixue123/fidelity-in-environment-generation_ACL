`timescale 1ps/1ps
module tb;

`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif
reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg clk_unused;reg rst,we_i,is_in_delayslot_i;reg[4:0]waddr_i,raddr_i;reg[31:0]data_i,excepttype_i,current_inst_addr_i;reg[5:0]int_i;
wire[31:0]data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut;wire timer_int_o_ref,timer_int_o_dut;
RefModule r(.*,.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule d(.*,.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
task check;begin `CHECK(data_o)`CHECK(count_o)`CHECK(compare_o)`CHECK(status_o)`CHECK(cause_o)`CHECK(epc_o)`CHECK(config_o)`CHECK(prid_o)`CHECK(timer_int_o)end endtask
integer i;initial begin rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;repeat(2)@(posedge clk);#1 rst=0;check;
for(i=0;i<1200;i=i+1)begin @(negedge clk);we_i=($urandom%4)==0;waddr_i=$urandom_range(9,14);raddr_i=$urandom_range(9,16);data_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;
 if(i%37==0)begin we_i=0;case((i/37)%6)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;endcase end else excepttype_i=0;
 @(posedge clk);#1;check;end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
