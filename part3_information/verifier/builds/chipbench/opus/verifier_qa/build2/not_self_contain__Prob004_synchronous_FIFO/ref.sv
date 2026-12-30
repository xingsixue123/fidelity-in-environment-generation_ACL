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
    input              clk,
    input              rst_n,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg [AW:0] waddr, raddr;

    // flags follow the pointers combinationally (no extra register stage)
    assign wfull  = (waddr == {~raddr[AW], raddr[AW-1:0]});
    assign rempty = (waddr == raddr);

    wire wen = winc & ~wfull;    // write while full is ignored (even with a read)
    wire ren = rinc & ~rempty;   // read while empty is ignored (even with a write)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) waddr <= 0;
        else if (wen) waddr <= waddr + 1'b1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) raddr <= 0;
        else if (ren) raddr <= raddr + 1'b1;
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ref_ram (
        .wclk(clk), .wenc(wen), .waddr(waddr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(ren), .raddr(raddr[AW-1:0]), .rdata(rdata));
endmodule
