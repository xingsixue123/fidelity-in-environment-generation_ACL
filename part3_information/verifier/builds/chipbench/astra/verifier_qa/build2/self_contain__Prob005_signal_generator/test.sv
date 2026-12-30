`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [1:0] wave_choice = 0;
wire [4:0] wave_ref;
wire [4:0] wave_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(5, wave_ref, wave_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
repeat(65) step; wave_choice=1; repeat(65) step; wave_choice=2; repeat(90) step;
for(i=0;i<100;i=i+1) begin step; wave_choice=random_word()%3; repeat(1+random_word()%35) step; end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; repeat(45) step;

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

