`timescale 1ps/1ps
module tb;
  reg clk=0,rst,we_i,is_in_delayslot_i; reg [4:0] waddr_i,raddr_i; reg [31:0] data_i,excepttype_i,current_inst_addr_i; reg [5:0] int_i;
  logic [31:0] data_ref,data_dut,count_ref,count_dut,compare_ref,compare_dut,status_ref,status_dut,cause_ref,cause_dut,epc_ref,epc_dut,config_ref,config_dut,prid_ref,prid_dut;
  logic timer_ref,timer_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(data_ref),.count_o(count_ref),.compare_o(compare_ref),.status_o(status_ref),.cause_o(cause_ref),.epc_o(epc_ref),.config_o(config_ref),.prid_o(prid_ref),.timer_int_o(timer_ref));
  TopModule dut(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(data_dut),.count_o(count_dut),.compare_o(compare_dut),.status_o(status_dut),.cause_o(cause_dut),.epc_o(epc_dut),.config_o(config_dut),.prid_o(prid_dut),.timer_int_o(timer_dut));
  always @(posedge clk) begin
    #1; samples++;
    if(data_dut!==data_ref||count_dut!==count_ref||compare_dut!==compare_ref||status_dut!==status_ref||
       cause_dut!==cause_ref||epc_dut!==epc_ref||config_dut!==config_ref||prid_dut!==prid_ref||timer_dut!==timer_ref) errors++;
  end
  initial begin
    rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;
    @(negedge clk); rst=0;
    for(i=0;i<500;i++) begin
      @(negedge clk);
      excepttype_i=(i%50==0)?32'h1:(i%60==0)?32'h8:(i%70==0)?32'ha:(i%80==0)?32'hc:(i%90==0)?32'hd:(i%95==0)?32'he:0;
      we_i=(i%9==0) && (excepttype_i==0);
      waddr_i=(i%27==0)?5'd9:(i%23==0)?5'd11:(i%19==0)?5'd12:(i%17==0)?5'd14:5'd0;
      data_i=$urandom;
      case(i%7)
        0:raddr_i=5'd9; 1:raddr_i=5'd11; 2:raddr_i=5'd12; 3:raddr_i=5'd13;
        4:raddr_i=5'd14; 5:raddr_i=5'd15; default:raddr_i=5'd16;
      endcase
      current_inst_addr_i=$urandom; is_in_delayslot_i=$urandom&1;
    end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
