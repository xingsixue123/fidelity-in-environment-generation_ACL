module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input  wclk,
    input  rclk,
    input  wrstn,
    input  rrstn,
    input  winc,
    input  rinc,
    input  [WIDTH-1:0] wdata,
    output wfull,
    output rempty,
    output [WIDTH-1:0] rdata
);
    localparam ASIZE = $clog2(DEPTH);
    reg [ASIZE:0] wptr, rptr;
    reg [ASIZE:0] wgray, rgray;
    reg [ASIZE:0] rgray_sync1, rgray_sync2;
    reg [ASIZE:0] wgray_sync1, wgray_sync2;
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg wfull_r, rempty_r;
    reg [WIDTH-1:0] rdata_r;
    integer i;

    initial begin
        for (i=0;i<DEPTH;i=i+1) mem[i] = {WIDTH{1'b0}};
    end

    wire write_en = winc && !wfull_r;
    wire read_en  = rinc && !rempty_r;
    wire [ASIZE:0] wptr_next = wptr + (write_en ? 1'b1 : 1'b0);
    wire [ASIZE:0] rptr_next = rptr + (read_en  ? 1'b1 : 1'b0);
    wire [ASIZE:0] wgray_next = (wptr_next >> 1) ^ wptr_next;
    wire [ASIZE:0] rgray_next = (rptr_next >> 1) ^ rptr_next;
    wire [ASIZE:0] wfull_next = (wgray_next == {~rgray_sync2[ASIZE:ASIZE-1], rgray_sync2[ASIZE-2:0]});
    wire [ASIZE:0] rempty_next = (rgray_next == wgray_sync2);

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wptr <= 0;
            wgray <= 0;
            wfull_r <= 1'b0;
            rgray_sync1 <= 0;
            rgray_sync2 <= 0;
        end else begin
            wptr <= wptr_next;
            wgray <= wgray_next;
            wfull_r <= wfull_next;
            rgray_sync1 <= rgray;
            rgray_sync2 <= rgray_sync1;
        end
    end

    always @(posedge wclk) begin
        if (write_en) mem[wptr[ASIZE-1:0]] <= wdata;
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rptr <= 0;
            rgray <= 0;
            rempty_r <= 1'b1;
            wgray_sync1 <= 0;
            wgray_sync2 <= 0;
            rdata_r <= {WIDTH{1'b0}};
        end else begin
            rptr <= rptr_next;
            rgray <= rgray_next;
            rempty_r <= rempty_next;
            wgray_sync1 <= wgray;
            wgray_sync2 <= wgray_sync1;
            if (read_en) rdata_r <= mem[rptr[ASIZE-1:0]];
        end
    end

    assign wfull = wfull_r;
    assign rempty = rempty_r;
    assign rdata = rdata_r;
endmodule
