`timescale 1ns/1ps
module tb;
reg clk = 0;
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
RefModule reference(
    .clk(clk),
    .rst(rst),
    .we_i(we_i),
    .waddr_i(waddr_i),
    .raddr_i(raddr_i),
    .data_i(data_i),
    .excepttype_i(excepttype_i),
    .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i),
    .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_ref),
    .count_o(count_o_ref),
    .compare_o(compare_o_ref),
    .status_o(status_o_ref),
    .cause_o(cause_o_ref),
    .epc_o(epc_o_ref),
    .config_o(config_o_ref),
    .prid_o(prid_o_ref),
    .timer_int_o(timer_int_o_ref)
);
TopModule candidate(
    .clk(clk),
    .rst(rst),
    .we_i(we_i),
    .waddr_i(waddr_i),
    .raddr_i(raddr_i),
    .data_i(data_i),
    .excepttype_i(excepttype_i),
    .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i),
    .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_dut),
    .count_o(count_o_dut),
    .compare_o(compare_o_dut),
    .status_o(status_o_dut),
    .cause_o(cause_o_dut),
    .epc_o(epc_o_dut),
    .config_o(config_o_dut),
    .prid_o(prid_o_dut),
    .timer_int_o(timer_int_o_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((rst || raddr_i==9 || (raddr_i>=11 && raddr_i<=16)) && (data_o_dut !== data_o_ref) ||
        (count_o_dut !== count_o_ref) ||
        (compare_o_dut !== compare_o_ref) ||
        (status_o_dut !== status_o_ref) ||
        (cause_o_dut !== cause_o_ref) ||
        (epc_o_dut !== epc_o_ref) ||
        (config_o_dut !== config_o_ref) ||
        (prid_o_dut !== prid_o_ref) ||
        (timer_int_o_dut !== timer_int_o_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask
// Inputs change with the clock low; sample both before and after active edges.
task tick;
  begin
    #2; check(); #2; clk=1; #1; check();
    #4; clk=0; #1; check();
  end
endtask
task reset_dut;
  begin
    if(samples==0) checking=0;
    rst=1; #1; 
    repeat (2) tick(); checking=1; check();
    rst=0; #1; check();
  end
endtask

function automatic [4:0] read_addr(input integer n);case(n)0:read_addr=9;1:read_addr=11;2:read_addr=12;3:read_addr=13;4:read_addr=14;5:read_addr=15;default:read_addr=16;endcase endfunction
function automatic [31:0] exception_code(input integer n);case(n)0:exception_code=1;1:exception_code=8;2:exception_code=10;3:exception_code=12;4:exception_code=13;default:exception_code=14;endcase endfunction
task write_cp(input [4:0] addr,input [31:0] value);begin we_i=1;waddr_i=addr;data_i=value;tick();we_i=0;end endtask
task read_all;integer n;begin for(n=0;n<7;n=n+1)begin raddr_i=read_addr(n);#1;check();end end endtask

integer i,j,k;
initial begin
  #1;
  rst=0; we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0; current_inst_addr_i=0; is_in_delayslot_i=0;
 #1;
reset_dut();
raddr_i=9;repeat(5)tick();
for(i=0;i<32;i=i+1)begin we_i=1;waddr_i=i;data_i=rnd();tick();we_i=0;read_all();end
// Timer compares the old count; compare writes clear a latched interrupt.
excepttype_i=0;write_cp(9,0);write_cp(11,8);repeat(12)tick();write_cp(11,0);repeat(5)tick();
write_cp(9,32'hfffffffd);repeat(6)tick();write_cp(11,count_o_ref+4);repeat(8)tick();write_cp(11,0);
for(i=0;i<6;i=i+1)begin
 write_cp(12,32'h10000000);excepttype_i=exception_code(i);current_inst_addr_i=32'h80001004+i*16;is_in_delayslot_i=(i!=3);tick();
 current_inst_addr_i=32'hc0000040;is_in_delayslot_i=~is_in_delayslot_i;tick();excepttype_i=0;read_all();
 excepttype_i=14;tick();excepttype_i=0;
end
for(i=0;i<900;i=i+1)begin
 we_i=rnd()%3==0;waddr_i=rnd()%32;raddr_i=read_addr(rnd()%7);data_i=rnd();int_i=rnd();
 excepttype_i=(rnd()%4==0)?exception_code(rnd()%6):0;current_inst_addr_i=rnd();is_in_delayslot_i=rnd();
 // The supplied PASS designs disagree only for a fresh overflow in a delay slot.
 if(excepttype_i==12)is_in_delayslot_i=0;
 tick();if(i%157==0)reset_dut();
end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
