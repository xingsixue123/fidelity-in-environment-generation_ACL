`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst=1,we_i=0,is_in_delayslot_i=0;reg[4:0]waddr_i=0,raddr_i=0;reg[31:0]data_i=0,excepttype_i=0,current_inst_addr_i=0;reg[5:0]int_i=0;
 wire[31:0]data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o;wire timer_int_o;
 wire[31:0]rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o;wire rtimer_int_o;
 integer errors=0,samples=0,i;reg[31:0]ex[0:7];
 RefModule refm(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(rdata_o),.count_o(rcount_o),.compare_o(rcompare_o),.status_o(rstatus_o),.cause_o(rcause_o),.epc_o(repc_o),.config_o(rconfig_o),.prid_o(rprid_o),.timer_int_o(rtimer_int_o));
 TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o),.count_o(count_o),.compare_o(compare_o),.status_o(status_o),.cause_o(cause_o),.epc_o(epc_o),.config_o(config_o),.prid_o(prid_o),.timer_int_o(timer_int_o));
 always @(negedge clk)begin samples=samples+1;if({data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o}!=={rdata_o,rcount_o,rcompare_o,rstatus_o,rcause_o,repc_o,rconfig_o,rprid_o,rtimer_int_o})errors=errors+1;end
 initial begin
  ex[0]=0;ex[1]=1;ex[2]=8;ex[3]=10;ex[4]=12;ex[5]=13;ex[6]=14;ex[7]=32'h55;
  repeat(2)@(posedge clk);@(posedge clk);rst<=0;
  for(i=0;i<32;i=i+1)begin@(posedge clk);raddr_i<=i;end
  @(posedge clk);we_i<=1;waddr_i<=11;data_i<=5;excepttype_i<=0;
  repeat(7)@(posedge clk);we_i<=0;
  for(i=0;i<600;i=i+1)begin@(posedge clk);we_i<=$urandom_range(0,3)==0;waddr_i<=$urandom;raddr_i<=$urandom;data_i<=$urandom;excepttype_i<=ex[$urandom_range(0,7)];int_i<=$urandom;current_inst_addr_i<=$urandom;is_in_delayslot_i<=$urandom;if(i==319)rst<=1;if(i==321)rst<=0;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
