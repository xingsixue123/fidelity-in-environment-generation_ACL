module TopModule #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input                  wclk,
    input                  rclk,
    input                  wrstn,
    input                  rrstn,
    input                  winc,
    input                  rinc,
    input  [WIDTH-1:0]    wdata,
    output reg             wfull,
    output reg             rempty,
    output [WIDTH-1:0]    rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] wbin, wptr;
    reg  [AW:0] rbin, rptr;
    reg  [AW:0] wq1, wq2;   // write pointer synchronized into rclk
    reg  [AW:0] rq1, rq2;   // read pointer synchronized into wclk

    wire [AW:0] wbin_next = wbin + ((winc & ~wfull) ? 1'b1 : 1'b0);
    wire [AW:0] rbin_next = rbin + ((rinc & ~rempty) ? 1'b1 : 1'b0);
    wire [AW:0] wgray_next = (wbin_next >> 1) ^ wbin_next;
    wire [AW:0] rgray_next = (rbin_next >> 1) ^ rbin_next;

    wire wfull_next  = (wgray_next == {~rq2[AW:AW-1], rq2[AW-2:0]});
    wire rempty_next = (rgray_next == wq2);

    // Write domain
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin  <= 0;
            wptr  <= 0;
            wfull <= 1'b0;
        end else begin
            wbin  <= wbin_next;
            wptr  <= wgray_next;
            wfull <= wfull_next;
        end
    end

    // Read domain
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin   <= 0;
            rptr   <= 0;
            rempty <= 1'b1;
        end else begin
            rbin   <= rbin_next;
            rptr   <= rgray_next;
            rempty <= rempty_next;
        end
    end

    // Pointer synchronizers
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) {wq2, wq1} <= 0;
        else        {wq2, wq1} <= {wq1, wptr};
    end

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) {rq2, rq1} <= 0;
        else        {rq2, rq1} <= {rq1, rptr};
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(winc & ~wfull), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(rinc & ~rempty), .raddr(rbin[AW-1:0]), .rdata(rdata)
    );
endmodule
