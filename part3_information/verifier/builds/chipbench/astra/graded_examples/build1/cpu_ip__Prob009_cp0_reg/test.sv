`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst=0;
reg we_i=0;
reg [4:0] waddr_i=0;
reg [4:0] raddr_i=0;
reg [31:0] data_i=0;
reg [31:0] excepttype_i=0;
reg [5:0] int_i=0;
reg [31:0] current_inst_addr_i=0;
reg is_in_delayslot_i=0;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule  candidate (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
function [4:0] addr(input integer n);case(n)0:addr=9;1:addr=11;2:addr=12;3:addr=13;4:addr=14;5:addr=15;default:addr=16;endcase endfunction
task write_reg(input [4:0] a,input [31:0] v);begin we_i=1;waddr_i=a;data_i=v;tick;we_i=0;end endtask
task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((data_o_ref !== data_o_dut) || (count_o_ref !== count_o_dut) || (compare_o_ref !== compare_o_dut) || (status_o_ref !== status_o_dut) || (cause_o_ref !== cause_o_dut) || (epc_o_ref !== epc_o_dut) || (config_o_ref !== config_o_dut) || (prid_o_ref !== prid_o_dut) || (timer_int_o_ref !== timer_int_o_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst=1; #1; 
   repeat(3) tick;
   rst=0; #1; check;
 end
endtask

initial begin
rst=1;raddr_i=9;repeat(2) tick;checking=1;check;rst=0;
raddr_i=9;
for(i=0;i<7;i=i+1) begin raddr_i=addr(i);tick;end
write_reg(9,0);write_reg(11,6);we_i=0;repeat(12) tick;
write_reg(11,0);we_i=0;repeat(5) tick;
write_reg(9,32'hfffffffd);we_i=0;repeat(7) tick;
for(i=0;i<1200;i=i+1) begin
 raddr_i=addr(random_word()%7);waddr_i=addr(random_word()%7);data_i=random_word();we_i=random_word()%3==0;
 int_i=random_word();current_inst_addr_i=random_word();is_in_delayslot_i=random_word();
 case(random_word()%10)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;default:excepttype_i=0;endcase
 if(excepttype_i==12) is_in_delayslot_i=0;
 tick;
end
we_i=0;excepttype_i=0;reset_again;repeat(10) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

