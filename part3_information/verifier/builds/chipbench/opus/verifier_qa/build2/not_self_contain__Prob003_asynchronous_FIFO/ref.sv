`default_nettype wire
// Provided dual-port RAM (supplied by the environment, not by the submission)
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end

endmodule

module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input              wclk,
    input              rclk,
    input              wrstn,
    input              rrstn,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] wbin, rbin;          // binary pointers (move on the accepting edge)
    reg  [AW:0] wgray_r, rgray_r;    // registered Gray copies (one edge later)
    reg  [AW:0] w2r_1, w2r_2;        // write pointer synchronised into rclk domain
    reg  [AW:0] r2w_1, r2w_2;        // read pointer synchronised into wclk domain

    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~r2w_2[AW:AW-1], r2w_2[AW-2:0]});
    assign rempty = (rgray == w2r_2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_r <= 0; r2w_1 <= 0; r2w_2 <= 0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_r <= wgray;
            r2w_1   <= rgray_r;
            r2w_2   <= r2w_1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_r <= 0; w2r_1 <= 0; w2r_2 <= 0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_r <= rgray;
            w2r_1   <= wgray_r;
            w2r_2   <= w2r_1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ref_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
