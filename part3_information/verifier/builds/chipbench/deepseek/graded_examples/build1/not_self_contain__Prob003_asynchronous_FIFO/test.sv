`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
    reg wclk=0; always #5 wclk=~wclk;
    reg rclk=0; always #7 rclk=~rclk;
    reg wrstn, rrstn, winc, rinc;
    reg [7:0] wdata;
    wire wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),
        .wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
    TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),
        .wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
    task check; begin
        samples=samples+1;
        if({wfull_d,rempty_d,rdata_d}!=={wfull_r,rempty_r,rdata_r}) begin
            if(errors<5) $display("MISMATCH at %0t: wi=%b ri=%b ref=%b/%b/%h dut=%b/%b/%h",$time,winc,rinc,wfull_r,rempty_r,rdata_r,wfull_d,rempty_d,rdata_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge wclk) begin #1; check; end
    always @(posedge rclk) begin #1; check; end
    initial begin
        wrstn=0; rrstn=0; winc=0; rinc=0; wdata=0;
        #30; wrstn=1;
        #13; rrstn=1;
        // Fill beyond full.
        for(i=0;i<22;i=i+1) begin
            @(negedge wclk); winc=1; wdata=i;
        end
        @(negedge wclk); winc=0;
        repeat(8) @(negedge rclk);
        // Drain beyond empty.
        for(i=0;i<22;i=i+1) begin
            @(negedge rclk); rinc=1;
        end
        @(negedge rclk); rinc=0;
        repeat(8) @(negedge wclk);
        // Concurrent and independent traffic in both domains.
        fork
            begin
                for(i=0;i<400;i=i+1) begin
                    @(negedge wclk); winc=($urandom%4)!=0; wdata=$urandom;
                end
                @(negedge wclk); winc=0;
            end
            begin
                for(i=0;i<400;i=i+1) begin
                    @(negedge rclk); rinc=($urandom%3)!=0;
                end
                @(negedge rclk); rinc=0;
            end
        join
        repeat(10) @(negedge wclk);
        wrstn=0; rrstn=0; #1; check;
        repeat(5) @(negedge wclk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
