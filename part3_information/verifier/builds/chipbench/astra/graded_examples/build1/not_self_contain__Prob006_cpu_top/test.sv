`timescale 1ns/1ps
module tb;
 reg clk=0,reset_n=1,inputReady=0,drive=0;
 reg [15:0] bus_input=0;
 wire [15:0] data_ref,data_dut,address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
 wire readM_ref,readM_dut;
 assign data_ref=drive?bus_input:16'bz;
 assign data_dut=drive?bus_input:16'bz;
 RefModule oracle(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_ref),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
 TopModule candidate(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_dut),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
 integer errors=0,samples=0,i,j,k;reg checking=0,completed=0;
 reg [31:0] rng=32'h3a49b1e5;
 function [31:0] random_word;begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);random_word=rng;end endfunction
 task check;begin if(checking) begin samples=samples+1;
 if({readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref} !== {readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut}) begin
 if(errors<5) $display("Mismatch time %0t pc %h/%h count %h/%h port %h/%h",$time,address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut);errors=errors+1;end end end endtask
 task tick;begin #2;check;clk=1;#2;check;clk=0;#2;check;end endtask
 task instruction(input [15:0] word,input integer wait_cycles);
 begin
 inputReady=0;drive=0;repeat(wait_cycles) tick;
 bus_input=word;drive=1;inputReady=1;tick;
 drive=0;inputReady=0;tick;
 end endtask
 function [15:0] rtype(input [1:0] rs,rt,rd,input [5:0] fn);rtype={4'hf,rs,rt,rd,fn};endfunction
 function [15:0] itype(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);itype={op,rs,rt,imm};endfunction
 task memory_instruction(input [15:0] word,input [15:0] value);
 begin
 instruction(word,2); // now in the memory-access cycle
 repeat(3) tick;
 inputReady=1;
 if(word[15:12]==7) begin drive=1;bus_input=value;end
 // Load writeback can occur on the acknowledgement edge or one edge later.
 // Before acknowledgement the address, enables and bus are still checked exactly.
 #2;check;clk=1;#2;clk=0;#2;
 inputReady=0;drive=0;
 if(word[15:12]==7) begin #2;clk=1;#2;check;clk=0;#2;check;end
 else check;
 tick;
 end endtask
 initial begin
 #1;reset_n=0;#2;checking=1;check;repeat(3) tick;reset_n=1;#2;check;
 // Every register, arithmetic function, sign boundary and WWD tri-state window.
 for(i=0;i<4;i=i+1) instruction(itype(6,0,i,8'h81+i),i);
 for(i=0;i<4;i=i+1) instruction(rtype(i,0,0,28),2);
 for(i=0;i<8;i=i+1) begin
 instruction(itype(6,0,0,8'h81),0);instruction(itype(5,0,0,8'h57),0);
 instruction(itype(4,0,1,8'hf3),1);
 instruction(rtype(0,1,2,i),i%3);instruction(rtype(2,0,0,28),1);
 end
 for(i=0;i<100;i=i+1) begin
 instruction(itype(4+(i%3),i%4,(i+1)%4,random_word()),i%4);
 instruction(rtype(i%4,(i+1)%4,(i+2)%4,i%8),0);
 instruction(rtype((i+2)%4,0,0,28),0);
 end
 // Branch equal/not equal and nonnegative signed branches, with taken/untaken paths.
 instruction(itype(6,0,0,0),0);instruction(itype(4,0,1,7),0);
 for(i=0;i<4;i=i+1) begin
 instruction(itype(0,0,1,8'hfd),1);instruction(itype(0,1,1,3),1);
 instruction(itype(1,0,0,4),1);instruction(itype(1,0,1,5),1);
 instruction(itype(2,1,0,3),1);instruction(itype(2,0,0,3),1);
 instruction(itype(3,1,0,3),1);instruction(itype(3,0,0,3),1);
 end
 instruction(16'h9123,2);instruction(16'ha456,1);instruction(rtype(3,0,0,28),0);
 instruction(rtype(1,0,2,26),1);instruction(rtype(2,0,0,28),0);instruction(rtype(3,0,0,25),1);
 // Loads and stores exercise bus direction, sign-extended effective addresses, and waits.
 for(i=0;i<20;i=i+1) begin
 memory_instruction(itype(7,0,1,8'hf0+i),random_word());
 instruction(rtype(1,0,0,28),1);
 memory_instruction(itype(8,0,1,i),0);
 end
 instruction(rtype(0,0,0,29),0);repeat(12) tick;
 reset_n=0;#1;check;repeat(3) tick;reset_n=1;tick;
 instruction(itype(4,0,0,9),0);instruction(rtype(0,0,0,28),0);
 completed=1;$finish;
 end
 initial begin #10000000;$display("TIMEOUT");$finish;end
 final begin if(!completed) errors=errors+1;$display("Mismatches: %0d in %0d samples",errors,samples);end
endmodule
