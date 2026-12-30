`timescale 1ns/1ps
module tb;
 reg clk=0,reset_n=1,inputReady=0;
 always #5 clk=~clk;
 wire readM_ref,readM_dut;
 wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
 tri [15:0] data_ref,data_dut;
 reg [15:0] drive,ram64=16'habcd;
 reg drive_en=0;
 assign data_ref=drive_en?drive:16'bz;
 assign data_dut=drive_en?drive:16'bz;
 RefModule ref_i(.readM(readM_ref),.address(address_ref),.data(data_ref),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_ref),.output_port(output_port_ref));
 TopModule dut_i(.readM(readM_dut),.address(address_dut),.data(data_dut),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_dut),.output_port(output_port_dut));
 integer errors=0,samples=0,k;
 task check; begin
 samples=samples+1;
 if(readM_ref!==readM_dut || address_ref!==address_dut || num_inst_ref!==num_inst_dut || output_port_ref!==output_port_dut || data_ref!==data_dut) begin
 errors=errors+1; if(errors<10) $display("Mismatch CPU at %0t ref=%h/%h/%h/%h/%h dut=%h/%h/%h/%h/%h",$time,readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref,readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut);
 end end endtask
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin #200000;$display("TIMEOUT");$finish;end
 function [15:0] instr(input [15:0] a);
 case(a)
 16'd0: instr=16'h4105;
 16'd1: instr=16'h4203;
 16'd2: instr=16'hf6c0;
 16'd3: instr=16'hfc1c;
 16'd4: instr=16'hf6c1;
 16'd5: instr=16'hfc1c;
 16'd6: instr=16'hf6c2;
 16'd7: instr=16'hfc1c;
 16'd8: instr=16'hf6c3;
 16'd9: instr=16'hfc1c;
 16'd10: instr=16'hf4c4;
 16'd11: instr=16'hfc1c;
 16'd12: instr=16'hf4c5;
 16'd13: instr=16'hfc1c;
 16'd14: instr=16'hf4c6;
 16'd15: instr=16'hfc1c;
 16'd16: instr=16'hf4c7;
 16'd17: instr=16'hfc1c;
 16'd18: instr=16'h570a;
 16'd19: instr=16'hfc1c;
 16'd20: instr=16'h6302;
 16'd21: instr=16'hfc1c;
 16'd22: instr=16'h8240;
 16'd23: instr=16'h7340;
 16'd24: instr=16'hfc1c;
 16'd25: instr=16'h1602;
 16'd26: instr=16'h0602;
 16'd27: instr=16'h437f;
 16'd28: instr=16'hfc1c;
 16'd29: instr=16'h2402;
 16'd30: instr=16'h437f;
 16'd31: instr=16'hf4c5;
 16'd32: instr=16'h3c02;
 16'd33: instr=16'h437f;
 16'd34: instr=16'ha025;
 16'd35: instr=16'h437f;
 16'd36: instr=16'h437f;
 16'd37: instr=16'hfc1c;
 16'd38: instr=16'h422a;
 16'd39: instr=16'hf819;
 16'd40: instr=16'h437f;
 16'd41: instr=16'h437f;
 16'd42: instr=16'h422e;
 16'd43: instr=16'hf85a;
 16'd44: instr=16'h437f;
 16'd45: instr=16'h437f;
 16'd46: instr=16'hf41c;
 16'd47: instr=16'hf01d;
 default:instr=16'hf01d;
 endcase
 endfunction
 always @(posedge clk) if(reset_n && !readM_ref && address_ref==16'd64 && data_ref!==16'bz) ram64<=data_ref;
 initial begin
 drive=0;#1;reset_n=0;#1;check();
 repeat(2) @(posedge clk);
 @(negedge clk);reset_n=1;
 for(k=0;k<250;k=k+1) begin
 @(negedge clk);
 if(k==120) begin reset_n=0;#1;check();end
 if(k==122) reset_n=1;
 inputReady=(k%9!=0);drive_en=readM_ref;drive=(address_ref==16'd64)?ram64:instr(address_ref);
 #1;check();@(posedge clk);#1;check();
 end
 $finish;end
endmodule
