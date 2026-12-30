module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  wire             clk,
    input  wire             rst_n,
    input  wire             winc,
    input  wire             rinc,
    input  wire [WIDTH-1:0] wdata,
    output wire             wfull,
    output wire             rempty,
    output wire [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);

    reg [ADDR_W:0] waddr;
    reg [ADDR_W:0] raddr;

    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            waddr <= {(ADDR_W+1){1'b0}};
        else if (wen)
            waddr <= waddr + {{ADDR_W{1'b0}}, 1'b1};
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            raddr <= {(ADDR_W+1){1'b0}};
        else if (ren)
            raddr <= raddr + {{ADDR_W{1'b0}}, 1'b1};
    end

    assign wfull  = (waddr[ADDR_W] != raddr[ADDR_W]) && (waddr[ADDR_W-1:0] == raddr[ADDR_W-1:0]);
    assign rempty = (waddr == raddr);

    dual_port_RAM #(
        .DEPTH(DEPTH),
        .WIDTH(WIDTH)
    ) u_ram (
        .wclk  (clk),
        .wenc  (wen),
        .waddr (waddr[ADDR_W-1:0]),
        .wdata (wdata),
        .rclk  (clk),
        .renc  (ren),
        .raddr (raddr[ADDR_W-1:0]),
        .rdata (rdata)
    );
endmodule
