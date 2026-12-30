`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst;
reg we_i;
reg [4:0] waddr_i;
reg [4:0] raddr_i;
reg [31:0] data_i;
reg [31:0] excepttype_i;
reg [5:0] int_i;
reg [31:0] current_inst_addr_i;
reg is_in_delayslot_i;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
RefModule oracle(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
wire [256:0] expected = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref};
wire [256:0] actual = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut};
wire [31:0] data_o_alt;
wire [31:0] count_o_alt;
wire [31:0] compare_o_alt;
wire [31:0] status_o_alt;
wire [31:0] cause_o_alt;
wire [31:0] epc_o_alt;
wire [31:0] config_o_alt;
wire [31:0] prid_o_alt;
wire timer_int_o_alt;
RefModule #(.REF_DELAY_OVERFLOW_PLUS4(1)) compat(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_alt), .count_o(count_o_alt), .compare_o(compare_o_alt), .status_o(status_o_alt), .cause_o(cause_o_alt), .epc_o(epc_o_alt), .config_o(config_o_alt), .prid_o(prid_o_alt), .timer_int_o(timer_int_o_alt));
wire [256:0] alternate={data_o_alt, count_o_alt, compare_o_alt, status_o_alt, cause_o_alt, epc_o_alt, config_o_alt, prid_o_alt, timer_int_o_alt};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad,alt_bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

        alt_bad=0;for(bitno=0;bitno<$bits(alternate);bitno=bitno+1)if(alternate[bitno] !== 1'bx && alternate[bitno] !== actual[bitno])alt_bad=1;
        bad=bad && alt_bad;
        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step;
    begin
      #2; check(); clk=1; #2; check(); clk=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst=1; #1; 
      
      step(); step(); checking=1; check();
      rst=0; #1; check();
    end
endtask
task write_reg(input [4:0] addr,input [31:0] value);
begin we_i=1;waddr_i=addr;data_i=value;raddr_i=addr;step();we_i=0;step();end
endtask
initial begin
clk='0; rst='0; we_i='0; waddr_i='0; raddr_i='0; data_i='0; excepttype_i='0; int_i='0; current_inst_addr_i='0; is_in_delayslot_i='0;
rst=0; #1; reset_dut();

for(i=9;i<=16;i=i+1)begin raddr_i=i;step();end
write_reg(9,32'hfffffffc);repeat(7)step();write_reg(9,10);write_reg(11,15);repeat(8)step();write_reg(11,0);repeat(3)step();
write_reg(13,32'hffffffff);write_reg(13,0);write_reg(12,32'h10000000);
for(i=0;i<6;i=i+1)begin
case(i)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;endcase
is_in_delayslot_i=(i!=3);current_inst_addr_i=32'h12340000+i*4;step();current_inst_addr_i=32'habcd0000+i*4;step();
excepttype_i=14;step();excepttype_i=0;
end
for(i=0;i<1000;i=i+1)begin
we_i=(rnd()%3==0);waddr_i=rnd()%32;raddr_i=9+rnd()%8;data_i=rnd();int_i=rnd();current_inst_addr_i=rnd();is_in_delayslot_i=rnd();
case(rnd()%10)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;default:excepttype_i=0;endcase
// Both documented and owner-accepted delay-slot overflow EPC forms are checked.

step();if(i==377)reset_dut();end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
