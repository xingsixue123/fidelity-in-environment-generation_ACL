`timescale 1ns/1ps
module tb;
logic wclk = 0;
logic rclk = 0;
logic wrstn = 0;
logic rrstn = 0;
logic winc = 0;
logic rinc = 0;
logic [7:0] wdata = 0;
wire wfull_ref;
wire wfull_dut;
wire rempty_ref;
wire rempty_dut;
wire [7:0] rdata_ref;
wire [7:0] rdata_dut;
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
RefModule reference(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));


always #5 wclk=~wclk; initial begin #2; forever #7 rclk=~rclk; end
task check;
    begin
        samples=samples+1;
        if ((!same(1, wfull_ref, wfull_dut)) || (!same(1, rempty_ref, rempty_dut)) || (!same(8, rdata_ref, rdata_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin #1; check; end
task step; begin @(negedge wclk); #2; end endtask

initial begin
    rrstn=1; #0.1; rrstn=0;
    wrstn=1; #1; wrstn=0; #1; check; repeat(3) @(negedge wclk); #2; wrstn=1;
    
rrstn=1;
for(k=0;k<8;k=k+1) begin
 step; winc=1; rinc=0;
 for(i=0;i<45;i=i+1) begin step; wdata=random_word(); end
 step; winc=0; rinc=1; repeat(65) step;
end
repeat(2200) begin step; winc=random_word(); rinc=random_word(); wdata=random_word(); end
step; winc=0; rinc=0; #1; wrstn=0; rrstn=0; #1; check;
repeat(4) step; wrstn=1; repeat(2) step; rrstn=1;
repeat(300) begin step; winc=random_word(); rinc=random_word(); wdata=random_word(); end

    @(posedge wclk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

// Supplied RAM, shared as a module definition (each instance has its own storage).
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
 input wclk,wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk,renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule

