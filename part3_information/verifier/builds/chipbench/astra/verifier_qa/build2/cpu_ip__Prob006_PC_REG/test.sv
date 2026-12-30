`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic [5:0] stall = 0;
logic flush = 0;
logic [31:0] new_pc = 0;
logic branch_flag_i = 0;
logic [31:0] branch_target_address_i = 0;
wire [31:0] pc_ref;
wire [31:0] pc_dut;
wire ce_ref;
wire ce_dut;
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
RefModule reference(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule dut(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(32, pc_ref, pc_dut)) || (!same(1, ce_ref, ce_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst=0; #1; rst=1; #1; check; repeat(3) @(negedge clk); #2; rst=0;
    
repeat(8) step;
step; branch_flag_i=1; branch_target_address_i=32'hfffffffc; step; branch_flag_i=0; repeat(6) step;
repeat(2000) begin step; stall=random_word(); flush=(random_word()%4==0); new_pc=random_word();
 branch_flag_i=random_word(); branch_target_address_i=random_word(); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

