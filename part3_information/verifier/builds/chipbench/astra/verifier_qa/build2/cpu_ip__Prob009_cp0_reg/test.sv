`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic we_i = 0;
logic [4:0] waddr_i = 0;
logic [4:0] raddr_i = 0;
logic [31:0] data_i = 0;
logic [31:0] excepttype_i = 0;
logic [5:0] int_i = 0;
logic [31:0] current_inst_addr_i = 0;
logic is_in_delayslot_i = 0;
wire [31:0] data_o_ref;
wire [31:0] data_o_dut;
wire [31:0] count_o_ref;
wire [31:0] count_o_dut;
wire [31:0] compare_o_ref;
wire [31:0] compare_o_dut;
wire [31:0] status_o_ref;
wire [31:0] status_o_dut;
wire [31:0] cause_o_ref;
wire [31:0] cause_o_dut;
wire [31:0] epc_o_ref;
wire [31:0] epc_o_dut;
wire [31:0] config_o_ref;
wire [31:0] config_o_dut;
wire [31:0] prid_o_ref;
wire [31:0] prid_o_dut;
wire timer_int_o_ref;
wire timer_int_o_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(32, data_o_ref, data_o_dut)) || (!same(32, count_o_ref, count_o_dut)) || (!same(32, compare_o_ref, compare_o_dut)) || (!same(32, status_o_ref, status_o_dut)) || (!same(32, cause_o_ref, cause_o_dut)) || (!same(32, epc_o_ref, epc_o_dut)) || (!same(32, config_o_ref, config_o_dut)) || (!same(32, prid_o_ref, prid_o_dut)) || (!same(1, timer_int_o_ref, timer_int_o_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask
task write_register(input [4:0] a,input [31:0] d); begin step; we_i=1; waddr_i=a; data_i=d; excepttype_i=0; step; we_i=0; end endtask
initial begin
    
    rst=0; #1; rst=1; #1; check; repeat(3) @(negedge clk); #2; rst=0;
    
step; raddr_i=9;
write_register(9,0); write_register(11,8); repeat(16) step;
write_register(11,0); repeat(5) step;
write_register(9,32'hfffffffc); repeat(8) step;
for(i=0;i<2;i=i+1) for(j=0;j<5;j=j+1) begin
 write_register(12,32'h10000000);
 step; is_in_delayslot_i=i; current_inst_addr_i=32'h80001000+j*4;
 case(j) 0:excepttype_i=1; 1:excepttype_i=8; 2:excepttype_i=10; 3:excepttype_i=12; 4:excepttype_i=13; endcase
 step; current_inst_addr_i=32'h90002000; is_in_delayslot_i=!i;
 step; excepttype_i=14; step; excepttype_i=0;
end
for(i=0;i<900;i=i+1) begin
 step; we_i=0; excepttype_i=0; int_i=0;
 current_inst_addr_i=random_word(); is_in_delayslot_i=random_word();
 case(random_word()%7) 0:raddr_i=9; 1:raddr_i=11; 2:raddr_i=12; 3:raddr_i=13;
 4:raddr_i=14; 5:raddr_i=15; 6:raddr_i=16; endcase
 case(random_word()%10)
  0:begin we_i=1; waddr_i=9; data_i=random_word()%50; end
  1:begin we_i=1; waddr_i=11; data_i=random_word()%50; end
  2:begin we_i=1; waddr_i=12; data_i=random_word(); end
  3:begin we_i=1; waddr_i=14; data_i=random_word(); end
  4:excepttype_i=1; 5:excepttype_i=8; 6:excepttype_i=10;
  7:excepttype_i=12; 8:excepttype_i=13; 9:excepttype_i=14;
 endcase
end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

