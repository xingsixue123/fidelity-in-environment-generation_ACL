`timescale 1ns/1ps
module tb;
 reg clk=0,reset_n=1,inputReady=0;
 reg bus_enable=0;
 reg [15:0] bus_word=0;
 wire [15:0] data_ref,data_dut,address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
 wire readM_ref,readM_dut;
 assign data_ref=bus_enable?bus_word:16'bz;
 assign data_dut=bus_enable?bus_word:16'bz;
 RefModule oracle(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_ref),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
 TopModule dut(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_dut),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
 integer errors=0,samples=0,i,j,k;
 reg done=0,checking=0;
 reg [31:0] seed=32'h87ac9135;
 reg [15:0] value1,value2;
 function [31:0] rng(input dummy);
  begin seed=seed^(seed<<13);seed=seed^(seed>>17);seed=seed^(seed<<5);rng=seed;end
 endfunction
 function [15:0] rinst(input [1:0] rs,input [1:0] rt,input [1:0] rd,input [5:0] f);
  rinst={4'hf,rs,rt,rd,f};
 endfunction
 function [15:0] iinst(input [3:0] op,input [1:0] rs,input [1:0] rt,input [7:0] imm);
  iinst={op,rs,rt,imm};
 endfunction
 function [15:0] boundary(input integer n);
  case(n)0:boundary=0;1:boundary=1;2:boundary=16'hffff;3:boundary=16'h8000;4:boundary=16'h7fff;5:boundary=16'ha55a;6:boundary=16'h5555;default:boundary=16'h00ff;endcase
 endfunction
 task check;
  begin if(checking)begin
   samples=samples+1;
   if({readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref} !== {readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut})begin
    if(errors<10)$display("CPU t=%0t read/address/count/out/bus expected %h %h %h %h %h, got %h %h %h %h %h",$time,readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref,readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut);
    errors=errors+1;
   end
  end end
 endtask
 task tick;
  begin #4;check();clk=1;#1;check();#4;clk=0;#1;check();end
 endtask
 task reset_cpu;
  begin
   inputReady=0;bus_enable=0;reset_n=1;#1;reset_n=0;#1;checking=1;check();
   tick();tick();reset_n=1;#1;check();
  end
 endtask
 // A transaction-level memory responder supplies the same instruction/load value
 // on the two isolated buses. Store data and bus release are checked separately.
 task issue(input [15:0] instruction,input [15:0] load_value,input integer fetch_wait,input integer memory_wait);
  integer t;
  begin
   inputReady=0;bus_enable=1;
   for(t=0;t<fetch_wait;t=t+1)begin bus_word=rng(0);tick();end
   bus_word=instruction;inputReady=1;tick();
   bus_enable=0;inputReady=0;tick();
   if(instruction[15:12]==7 || instruction[15:12]==8)begin
    bus_enable=(instruction[15:12]==7);bus_word=load_value;
    repeat(memory_wait)tick();
    inputReady=1;tick();inputReady=0;bus_enable=0;
   end
  end
 endtask
 initial begin
  reset_cpu();
  // Observe reset values in all registers.
  for(i=0;i<4;i=i+1)issue(rinst(i,0,0,28),0,i,0);
  for(i=0;i<8;i=i+1)for(j=0;j<8;j=j+1)begin
   value1=boundary(i);value2=boundary(j);
   issue(iinst(7,0,1,8'h7f),value1,1,2);
   issue(iinst(7,0,2,8'h80),value2,2,1);
   for(k=0;k<8;k=k+1)begin
    issue(rinst(1,2,3,k),0,k%3,0);issue(rinst(3,0,0,28),0,0,0);
   end
   issue(iinst(8,1,3,8'hff),0,1,3);
   issue(iinst(0,1,2,8'hfe),0,0,0);issue(iinst(1,1,2,8'h7f),0,0,0);
   issue(iinst(2,1,0,8'h80),0,0,0);issue(iinst(3,1,0,8'h03),0,0,0);
  end
  // Immediate sign-extension, destination/source aliasing and all immediates.
  for(i=0;i<256;i=i+1)begin
   issue(iinst(6,0,1,i),0,0,0);issue(iinst(4,1,1,i),0,0,0);issue(rinst(1,0,0,28),0,0,0);
   issue(iinst(5,1,2,i),0,0,0);issue(rinst(2,0,0,28),0,0,0);
  end
  // Jump high-nibble preservation and link values, including PC wrap.
  for(i=0;i<32;i=i+1)begin
   issue(iinst(7,0,1,0),i==0?16'hffff:rng(0),0,1);
   issue(rinst(1,0,2,25),0,0,0);
   issue({4'ha,12'hbcd},0,1,0);issue(rinst(3,0,0,28),0,0,0);
   issue(rinst(1,0,2,26),0,0,0);issue(rinst(2,0,0,28),0,0,0);
   issue({4'h9,12'h123},0,0,0);
  end
  for(i=0;i<300;i=i+1)begin
   issue(iinst(7,0,1,rng(0)),rng(0),i%4,i%5);
   issue(iinst(7,0,2,rng(0)),rng(0),i%2,i%3);
   issue(rinst(1,2,i%4,i%8),0,0,0);
   for(j=0;j<4;j=j+1)issue(rinst(j,0,0,28),0,0,0);
  end
  // Reset aborts fetch, execute, and both memory wait states.
  for(i=0;i<4;i=i+1)begin
   bus_enable=1;bus_word=i==0?rinst(0,0,0,28):iinst(i==1?7:8,0,1,3);inputReady=1;tick();inputReady=0;bus_enable=0;
   if(i!=0)tick();reset_cpu();issue(rinst(1,0,0,28),0,0,0);
  end
  // Halt stops fetch/count until reset.
  issue(rinst(0,0,0,29),0,0,0);inputReady=1;repeat(8)tick();reset_cpu();
  // Full 16-bit retired-instruction rollover.
  for(i=0;i<65550;i=i+1)issue(iinst(4,1,1,1),0,0,0);
  issue(rinst(1,0,0,28),0,0,0);
  done=1;$finish;
 end
 initial begin #10000000;$display("TIMEOUT");$finish;end
 final begin if(!done)errors=errors+1;$display("Mismatches: %0d in %0d samples",errors,samples);end
endmodule
