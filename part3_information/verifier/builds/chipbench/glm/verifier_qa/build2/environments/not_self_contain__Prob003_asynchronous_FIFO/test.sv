`timescale 1ps/1ps
module tb;
reg wclk = 0;
reg rclk = 0;
always #5 wclk = ~wclk;
always #7 rclk = ~rclk;
integer stats_errors = 0;
integer stats_samples = 0;
reg wrstn = 0;
reg rrstn = 0;
reg winc = 0;
reg rinc = 0;
reg [7:0] wdata = 0;
wire wfull_ref, rempty_ref;
wire [7:0] rdata_ref;
wire wfull_dut, rempty_dut;
wire [7:0] rdata_dut;

RefModule ref_i(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule dut_i(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

task sample;
    begin
        stats_samples = stats_samples + 1;
        if (!(wfull_ref === 1'bx) && wfull_ref !== wfull_dut) stats_errors = stats_errors + 1;
        if (!(rempty_ref === 1'bx) && rempty_ref !== rempty_dut) stats_errors = stats_errors + 1;
        if (!(rdata_ref === 8'bx) && rdata_ref !== rdata_dut) stats_errors = stats_errors + 1;
    end
endtask

always @(posedge wclk) begin #3 sample; end
always @(posedge rclk) begin #3 sample; end

initial begin
    wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
    #100;
    wrstn = 1; rrstn = 1;
    #200;
    fork
        begin
            repeat (700) begin @(posedge wclk); #2 begin winc = $urandom; wdata = $urandom; end end
        end
        begin
            repeat (700) begin @(posedge rclk); #2 rinc = $urandom; end
        end
        begin
            #400; wrstn = 0; #50; wrstn = 1; rrstn = 0; #50; rrstn = 1;
        end
    join
    $finish;
end

initial begin
    #20000000;
    $display("TIMEOUT");
    $finish;
end
final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
endmodule
