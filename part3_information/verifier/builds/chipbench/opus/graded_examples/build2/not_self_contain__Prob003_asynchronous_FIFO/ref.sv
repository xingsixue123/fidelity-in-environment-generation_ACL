// Reference asynchronous FIFO (WIDTH=8, DEPTH=16 by default).
//  - write accepted when winc && !wfull (wclk), read when rinc && !rempty (rclk)
//  - binary pointers advance at the accepting edge; their Gray codes are registered
//    one edge of the own clock later and synchronised by two flops of the other clock
//    ("one edge of its own clock plus two edges of the other clock")
//  - wfull / rempty are combinational: they rise right after the edge that writes the
//    last free entry / reads the last stored entry
//  - rdata is registered like the provided RAM read port (updated by accepted reads,
//    held otherwise); don't care (X) before the first read and after a reset.
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input                  wclk,
    input                  rclk,
    input                  wrstn,
    input                  rrstn,
    input                  winc,
    input                  rinc,
    input      [WIDTH-1:0] wdata,
    output                 wfull,
    output                 rempty,
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0] wbin, rbin, wgray_r, rgray_r, w2r_1, w2r_2, r2w_1, r2w_2;
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~r2w_2[AW:AW-1], r2w_2[AW-2:0]});
    assign rempty = (rgray == w2r_2);

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= '0; wgray_r <= '0; r2w_1 <= '0; r2w_2 <= '0;
        end else begin
            if (winc && !wfull) begin
                mem[wbin[AW-1:0]] <= wdata;
                wbin <= wbin + 1'b1;
            end
            wgray_r <= wgray;
            r2w_1   <= rgray_r;
            r2w_2   <= r2w_1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= '0; rgray_r <= '0; w2r_1 <= '0; w2r_2 <= '0;
            rdata <= 'x;
        end else begin
            if (rinc && !rempty) begin
                rdata <= mem[rbin[AW-1:0]];
                rbin  <= rbin + 1'b1;
            end
            rgray_r <= rgray;
            w2r_1   <= wgray_r;
            w2r_2   <= w2r_1;
        end
    end
endmodule

// Provided dual-port RAM: the evaluation compiles it together with TopModule
// (the prompt tells designers not to define it).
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
