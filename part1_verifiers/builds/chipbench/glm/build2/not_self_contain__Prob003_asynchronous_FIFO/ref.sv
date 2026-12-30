module RefModule #(
    parameter DEPTH = 16,
    parameter WIDTH = 8
)(
    input wclk, rclk, wrstn, rrstn, winc, rinc,
    input [WIDTH-1:0] wdata,
    output logic wfull, rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam AW=$clog2(DEPTH);
    logic [AW:0] wptr, rptr, wq1, wq2, rq1, rq2;
    logic [WIDTH-1:0] mem [0:DEPTH-1];
    wire [AW:0] wgray = (wptr>>1) ^ wptr;
    wire [AW:0] rgray = (rptr>>1) ^ rptr;
    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin wptr<=0; wq1<=0; wq2<=0; end
        else begin wq1<=rgray; wq2<=wq1; if (winc && !wfull) wptr<=wptr+1; end
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin rptr<=0; rq1<=0; rq2<=0; rdata<=0; end
        else begin rq1<=wgray; rq2<=rq1; if (rinc && !rempty) rptr<=rptr+1; end
    end
    integer ref_mem_i;
    always_ff @(posedge wclk or negedge wrstn) begin
        if (winc && !wfull) mem[wptr[AW-1:0]] <= wdata;
        if (!wrstn) for (ref_mem_i=0; ref_mem_i<DEPTH; ref_mem_i=ref_mem_i+1) mem[ref_mem_i] <= 0;
    end
    assign wfull = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);
    always_ff @(posedge rclk or negedge rrstn)
        if (!rrstn) rdata <= 0; else if (rinc && !rempty) rdata <= mem[rptr[AW-1:0]];
endmodule
