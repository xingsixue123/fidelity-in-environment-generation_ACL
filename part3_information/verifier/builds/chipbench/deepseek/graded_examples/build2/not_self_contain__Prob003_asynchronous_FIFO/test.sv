`timescale 1ps/1ps
module stimulus_gen (
    input wclk,
    input rclk,
    output logic wrstn, rrstn,
    output logic winc, rinc,
    output logic [7:0] wdata
);
    integer k;
    initial begin
        wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
        repeat (4) @(posedge wclk);
        wrstn <= 1; rrstn <= 1;
        // Directed fill without reads
        repeat (20) @(posedge wclk) begin winc <= 1; wdata <= wdata + 8'h11; end
        @(posedge wclk) winc <= 0;
        repeat (20) @(posedge rclk) rinc <= 0;
        // Directed drain without writes
        repeat (20) @(posedge rclk) rinc <= 1;
        @(posedge rclk) rinc <= 0;
        // Random mixed traffic
        for (k = 0; k < 3000; k = k + 1) begin
            @(posedge wclk);
            winc <= (($urandom % 4) != 0);
            wdata <= $urandom;
            if (($urandom % 3) == 0) begin
                @(posedge rclk);
                rinc <= ($urandom % 2);
            end
        end
        #1 $finish;
    end
endmodule

module tb;
    reg wclk = 0;
    reg rclk = 0;
    always #5 wclk = ~wclk;
    always #7 rclk = ~rclk;
    logic wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;
    logic wf_r, wf_d, re_r, re_d;
    logic [7:0] rd_r, rd_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                      .winc(winc), .rinc(rinc), .wdata(wdata));
    RefModule r(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wf_r), .rempty(re_r), .rdata(rd_r));
    TopModule d(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wf_d), .rempty(re_d), .rdata(rd_d));
    always @(posedge wclk) begin #1; samples=samples+1; if ({wf_r,re_r,rd_r} !== {wf_d,re_d,rd_d}) errors=errors+1; end
    always @(negedge wclk) begin #1; samples=samples+1; if ({wf_r,re_r,rd_r} !== {wf_d,re_d,rd_d}) errors=errors+1; end
    always @(posedge rclk) begin #1; samples=samples+1; if ({wf_r,re_r,rd_r} !== {wf_d,re_d,rd_d}) errors=errors+1; end
    always @(negedge rclk) begin #1; samples=samples+1; if ({wf_r,re_r,rd_r} !== {wf_d,re_d,rd_d}) errors=errors+1; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
