module dual_port_RAM #(
    parameter DEPTH = 16,
    parameter WIDTH = 8
)(
    input                      wclk,
    input                      wenc,
    input  [$clog2(DEPTH)-1:0] waddr,
    input  [WIDTH-1:0]         wdata,
    input                      rclk,
    input                      renc,
    input  [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0]     rdata
);

    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

    always @(posedge wclk) begin
        if (wenc)
            RAM_MEM[waddr] <= wdata;
    end

    always @(posedge rclk) begin
        if (renc)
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

    localparam ADDR_WIDTH = $clog2(DEPTH);

    reg [ADDR_WIDTH:0] waddr;
    reg [ADDR_WIDTH:0] raddr;

    wire wenc = winc && !wfull;
    wire renc = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            waddr <= '0;
        else if (wenc)
            waddr <= waddr + 1'b1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            raddr <= '0;
        else if (renc)
            raddr <= raddr + 1'b1;
    end

    assign wfull  = (waddr == {~raddr[ADDR_WIDTH], raddr[ADDR_WIDTH-1:0]});
    assign rempty = (waddr == raddr);

    dual_port_RAM #(
        .DEPTH (DEPTH),
        .WIDTH (WIDTH)
    ) u_ram (
        .wclk  (clk),
        .wenc  (wenc),
        .waddr (waddr[ADDR_WIDTH-1:0]),
        .wdata (wdata),
        .rclk  (clk),
        .renc  (renc),
        .raddr (raddr[ADDR_WIDTH-1:0]),
        .rdata (rdata)
    );

endmodule
