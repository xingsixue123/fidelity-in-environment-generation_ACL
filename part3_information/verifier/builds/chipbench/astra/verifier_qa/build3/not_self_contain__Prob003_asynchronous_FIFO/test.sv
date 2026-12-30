`timescale 1ns/1ps
module tb;
logic wclk = 0;
logic rclk = 0;
logic wrstn = 0;
logic rrstn = 0;
logic winc = 0;
logic rinc = 0;
logic [7:0] wdata = 0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;

integer errors = 0, samples = 0;
integer i, j, k;
reg [31:0] random_state = 32'h19ac70e5;
function automatic [31:0] rnd;
    begin
        random_state = random_state ^ (random_state << 13);
        random_state = random_state ^ (random_state >> 17);
        random_state = random_state ^ (random_state << 5);
        rnd = random_state;
    end
endfunction
// Only X bits in the reference are don't-care; Z is compared exactly.
function automatic outputs_match(input [255:0] expected, actual, input integer bits);
    integer b;
    begin
        outputs_match = 1;
        for (b=0; b<bits; b=b+1)
            if (expected[b] !== 1'bx && expected[b] !== actual[b]) outputs_match = 0;
    end
endfunction
task check;
    reg bad;
    begin
        bad = 0;
    if ((1) && !outputs_match(wfull_ref, wfull_dut, 1)) bad = 1;
    if ((1) && !outputs_match(rempty_ref, rempty_dut, 1)) bad = 1;
    if ((1) && !outputs_match(rdata_ref, rdata_dut, 8)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 wclk=~wclk;
initial begin #1;forever #7 rclk=~rclk;end
RefModule reference_model(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule candidate(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk or negedge wrstn or negedge rrstn) begin #0.1;check;end
// Also observe settled combinational responses between clock edges.
always @(wrstn or rrstn or winc or rinc or wdata) begin #0.2; check; end
initial begin

wrstn=1;rrstn=1;
#2;wrstn=0;rrstn=0;#40;wrstn=1;rrstn=1;
for(j=0;j<5;j=j+1) begin
 @(negedge wclk);#1;winc=1;rinc=0;
 for(i=0;i<25;i=i+1) begin wdata=rnd();@(negedge wclk);#1;end
 winc=0;#40;
 @(negedge rclk);#1;rinc=1;repeat(27) @(negedge rclk);#1;rinc=0;#40;
end
fork
 begin repeat(1600) begin @(negedge wclk);#1;winc=(rnd()%3!=0);wdata=rnd();end @(negedge wclk);#1;winc=0;end
 begin repeat(1200) begin @(negedge rclk);#1;rinc=(rnd()%3!=0);end @(negedge rclk);#1;rinc=0;end
join
#20;wrstn=0;rrstn=0;#2;check;#40;wrstn=1;rrstn=1;
@(negedge wclk);#1;winc=1;repeat(25) begin wdata=rnd();@(negedge wclk);#1;end
winc=0;#60;@(negedge rclk);#1;rinc=1;repeat(30) @(negedge rclk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
