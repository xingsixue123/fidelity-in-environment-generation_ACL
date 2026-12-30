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

    // binary pointers (one extra wrap bit) and their combinational Gray codes
    reg  [AW:0] wbin, rbin;
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    // Gray pointers registered once in their own domain (the "one edge of its own clock")
    reg  [AW:0] wptr, rptr;
    // two-flop synchronizers into the other domain ("two edges of the other clock")
    reg  [AW:0] wptr_s1, wptr_s2;   // rclk domain
    reg  [AW:0] rptr_s1, rptr_s2;   // wclk domain

    wire full_i  = (wgray == {~rptr_s2[AW:AW-1], rptr_s2[AW-2:0]});
    wire empty_i = (rgray == wptr_s2);
    wire wenc    = winc & ~full_i;
    wire renc    = rinc & ~empty_i;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin    <= '0;
            wptr    <= '0;
            rptr_s1 <= '0;
            rptr_s2 <= '0;
        end else begin
            if (wenc) wbin <= wbin + 1'b1;
            wptr    <= wgray;
            rptr_s1 <= rptr;
            rptr_s2 <= rptr_s1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin    <= '0;
            rptr    <= '0;
            wptr_s1 <= '0;
            wptr_s2 <= '0;
        end else begin
            if (renc) rbin <= rbin + 1'b1;
            rptr    <= rgray;
            wptr_s1 <= wptr;
            wptr_s2 <= wptr_s1;
        end
    end

    wire [WIDTH-1:0] ram_rdata;
    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wenc), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(renc), .raddr(rbin[AW-1:0]), .rdata(ram_rdata)
    );

    // rdata is don't-care (X) from time 0 / any read-domain reset until the first
    // accepted read after it (the RAM output register has no specified reset value).
    reg rdata_unknown = 1'b1;
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn)    rdata_unknown <= 1'b1;
        else if (renc) rdata_unknown <= 1'b0;
    end

    assign wfull  = full_i;
    assign rempty = empty_i;
    assign rdata  = rdata_unknown ? {WIDTH{1'bx}} : ram_rdata;
endmodule
