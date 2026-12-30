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
    localparam ADDRSIZE = $clog2(DEPTH);

    reg [ADDRSIZE-1:0] wptr, rptr;
    reg [ADDRSIZE:0]   count;

    assign wfull  = (count == DEPTH);
    assign rempty = (count == 0);

    wire accept_w = winc && !wfull;
    wire accept_r = rinc && !rempty;
    wire [ADDRSIZE:0] count_next = count + {{ADDRSIZE{1'b0}}, accept_w} - {{ADDRSIZE{1'b0}}, accept_r};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= {ADDRSIZE{1'b0}};
            rptr <= {ADDRSIZE{1'b0}};
            count <= {(ADDRSIZE+1){1'b0}};
        end else begin
            count <= count_next;
            if (accept_w)
                wptr <= (wptr == DEPTH - 1) ? {ADDRSIZE{1'b0}} : wptr + {{(ADDRSIZE-1){1'b0}}, 1'b1};
            if (accept_r)
                rptr <= (rptr == DEPTH - 1) ? {ADDRSIZE{1'b0}} : rptr + {{(ADDRSIZE-1){1'b0}}, 1'b1};
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk),
        .wenc(accept_w),
        .waddr(wptr),
        .wdata(wdata),
        .rclk(clk),
        .renc(accept_r),
        .raddr(rptr),
        .rdata(rdata)
    );
endmodule

module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk,
    input wenc,
    input [$clog2(DEPTH)-1:0] waddr,
    input [WIDTH-1:0] wdata,
    input rclk,
    input renc,
    input [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) begin
        if (wenc) RAM_MEM[waddr] <= wdata;
    end
    always @(posedge rclk) begin
        if (renc) rdata <= RAM_MEM[raddr];
    end
endmodule
