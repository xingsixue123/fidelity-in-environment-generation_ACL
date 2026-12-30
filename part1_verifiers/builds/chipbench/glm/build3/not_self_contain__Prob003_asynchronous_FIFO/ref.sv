module RefModule (
    input wire clk,
    input logic winc,
    input logic rinc,
    input logic [7:0] wdata,
    input wire wclk,
    input wire rclk,
    input logic wrstn,
    input logic rrstn,
    output logic wfull,
    output logic rempty,
    output logic [7:0] rdata
);
    localparam DEPTH = 16, ADDR = 4;
    logic [ADDR-1:0] wbin, wgray, wgray_sync1, wgray_sync2, rbin, rgray, rgray_sync1, rgray_sync2;
    logic [7:0] mem [0:DEPTH-1];
    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0;
            wgray <= 0;
            wfull <= 0;
        end else begin
            if (winc && !wfull) begin
                mem[wbin[ADDR-1:0]] <= wdata;
                wbin <= wbin + 1;
                wgray <= (wbin + 1) ^ ((wbin + 1) >> 1);
            end
            wfull <= ((wbin + (winc && !wfull)) ^ ((wbin + (winc && !wfull)) >> 1)) == {~rgray_sync2[ADDR-1:ADDR-2], rgray_sync2[ADDR-3:0]};
        end
    end
    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            rgray_sync1 <= 0;
            rgray_sync2 <= 0;
        end else begin
            rgray_sync1 <= rgray;
            rgray_sync2 <= rgray_sync1;
        end
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0;
            rgray <= 0;
            rempty <= 1;
            rdata <= 0;
        end else begin
            if (rinc && !rempty) begin
                rdata <= mem[rbin[ADDR-1:0]];
                rbin <= rbin + 1;
                rgray <= (rbin + 1) ^ ((rbin + 1) >> 1);
            end
            rempty <= ((rbin + 1) ^ ((rbin + 1) >> 1)) == wgray_sync2;
        end
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) wgray_sync1 <= 0;
        else wgray_sync1 <= wgray;
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) wgray_sync2 <= 0;
        else wgray_sync2 <= wgray_sync1;
    end
endmodule

