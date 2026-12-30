`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic read_en = 0;
logic write_en = 0;
logic [7:0] read_addr = 0;
logic [7:0] write_addr = 0;
logic [3:0] write_data = 0;
wire [3:0] read_data_ref;
wire [3:0] read_data_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(4, read_data_ref, read_data_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
for(i=0;i<8;i=i+1) begin step; read_en=1; read_addr=i; end
for(i=0;i<8;i=i+1) begin step; read_en=0; write_en=1; write_addr=i; write_data=i+8; end
for(i=0;i<8;i=i+1) begin step; write_en=0; read_en=1; read_addr=i; end
repeat(1400) begin step; read_en=random_word(); write_en=random_word(); read_addr=random_word()%8;
 write_addr=(random_word()%2)?read_addr:random_word()%8; write_data=random_word(); end
step; read_en=0; write_en=0;
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1;
for(i=0;i<8;i=i+1) begin step; write_en=1; write_addr=i; write_data=random_word(); end
for(i=0;i<8;i=i+1) begin step; write_en=0; read_en=1; read_addr=i; end
repeat(40) begin step; read_en=random_word(); read_addr=random_word()%8; end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

