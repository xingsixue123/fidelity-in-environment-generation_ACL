module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  wire              wclk,
    input  wire              rclk,
    input  wire              wrstn,
    input  wire              rrstn,
    input  wire              winc,
    input  wire              rinc,
    input  wire [WIDTH-1:0]  wdata,
    output reg               wfull,
    output reg               rempty,
    output reg  [WIDTH-1:0]  rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0] wbin, wgray, rbin, rgray;
    reg [AW:0] wq1_rgray, wq2_rgray, rq1_wgray, rq2_wgray;
    wire [AW:0] wbinnext = wbin + (winc && !wfull);
    wire [AW:0] rbinnext = rbin + (rinc && !rempty);
    wire [AW:0] wgraynext = (wbinnext >> 1) ^ wbinnext;
    wire [AW:0] rgraynext = (rbinnext >> 1) ^ rbinnext;
    wire [AW:0] wfull_compare = {~wq2_rgray[AW:AW-1], wq2_rgray[AW-2:0]};

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray <= 0; wfull <= 1'b0;
        end else begin
            wbin <= wbinnext;
            wgray <= wgraynext;
            wfull <= (wgraynext == wfull_compare);
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray <= 0; rempty <= 1'b1;
        end else begin
            rbin <= rbinnext;
            rgray <= rgraynext;
            rempty <= (rgraynext == rq2_wgray);
        end
    end

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin wq1_rgray <= 0; wq2_rgray <= 0; end
        else begin wq1_rgray <= rgray; wq2_rgray <= wq1_rgray; end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin rq1_wgray <= 0; rq2_wgray <= 0; end
        else begin rq1_wgray <= wgray; rq2_wgray <= rq1_wgray; end
    end

    always @(posedge wclk) begin
        if (winc && !wfull) mem[wbin[AW-1:0]] <= wdata;
    end

    always @(posedge rclk) begin
        if (rinc && !rempty) rdata <= mem[rbin[AW-1:0]];
    end
endmodule
