module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input wclk,
    input rclk,
    input wrstn,
    input rrstn,
    input winc,
    input rinc,
    input [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output [WIDTH-1:0] rdata
);
    localparam ADDR = $clog2(DEPTH);
    reg [ADDR:0] wbin, rbin;
    reg [ADDR:0] wgray, rgray;
    reg [ADDR:0] wq1, wq2, rq1, rq2;
    wire wenc = winc && !wfull;
    wire renc = rinc && !rempty;
    wire [ADDR:0] wbin_next = wbin + (wenc ? 1'b1 : 1'b0);
    wire [ADDR:0] rbin_next = rbin + (renc ? 1'b1 : 1'b0);
    function [ADDR:0] b2g(input [ADDR:0] b);
        begin b2g = (b >> 1) ^ b; end
    endfunction
    function [ADDR:0] g2b(input [ADDR:0] g);
        integer j;
        begin
            g2b[ADDR] = g[ADDR];
            for (j = ADDR-1; j >= 0; j = j - 1)
                g2b[j] = g2b[j+1] ^ g[j];
        end
    endfunction
    wire [ADDR:0] rbin_sync = g2b(rq2);
    wire [ADDR:0] wbin_sync = g2b(wq2);
    wire wfull_next = (wbin_next[ADDR] != rbin_sync[ADDR]) &&
                      (wbin_next[ADDR-1:0] == rbin_sync[ADDR-1:0]);
    wire rempty_next = (rbin_next == wbin_sync);

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram (
        .wclk(wclk), .wenc(wenc), .waddr(wbin[ADDR-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(renc), .raddr(rbin[ADDR-1:0]), .rdata(rdata)
    );

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray <= 0; rq1 <= 0; rq2 <= 0; wfull <= 1'b0;
        end else begin
            wbin <= wbin_next;
            wgray <= b2g(wbin);
            rq1 <= rgray;
            rq2 <= rq1;
            wfull <= wfull_next;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray <= 0; wq1 <= 0; wq2 <= 0; rempty <= 1'b1;
        end else begin
            rbin <= rbin_next;
            rgray <= b2g(rbin);
            wq1 <= wgray;
            wq2 <= wq1;
            rempty <= rempty_next;
        end
    end
endmodule
