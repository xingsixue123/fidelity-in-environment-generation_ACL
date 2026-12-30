module RefModule #(parameter DEPTH=16, parameter WIDTH=8)(
    input  logic wclk,
    input  logic rclk,
    input  logic wrstn,
    input  logic rrstn,
    input  logic winc,
    input  logic rinc,
    input  logic [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);
    logic [ADDR_W:0] wptr, rptr, wq1_rptr, wq2_rptr, rq1_wptr, rq2_wptr;
    logic [ADDR_W:0] wbin, rbin, wgray, rgray;
    logic [WIDTH-1:0] mem [0:DEPTH-1];

    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin wbin <= 0; wgray <= 0; wptr <= 0; wq1_rptr <= 0; wq2_rptr <= 0; end
        else begin
            wq1_rptr <= rgray; wq2_rptr <= wq1_rptr;
            if (winc && !wfull) begin
                mem[wbin[ADDR_W-1:0]] <= wdata;
                wbin <= wbin + 1;
                wgray <= (wbin + 1) ^ ((wbin + 1) >> 1);
            end
            wptr <= wgray;
        end
    end

    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin rbin <= 0; rgray <= 0; rptr <= 0; rq1_wptr <= 0; rq2_wptr <= 0; rdata <= 0; end
        else begin
            rq1_wptr <= wgray; rq2_wptr <= rq1_wptr;
            if (rinc && !rempty) begin
                rdata <= mem[rbin[ADDR_W-1:0]];
                rbin <= rbin + 1;
                rgray <= (rbin + 1) ^ ((rbin + 1) >> 1);
            end
            rptr <= rgray;
        end
    end

    assign wfull = (wgray == {~rq2_wptr[ADDR_W:ADDR_W-1], rq2_wptr[ADDR_W-2:0]});
    assign rempty = (rgray == rq2_wptr);
endmodule
