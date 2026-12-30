module RefModule #(
    parameter DEPTH = 16,
    parameter WIDTH = 8
)(
    input clk, rst_n, winc, rinc,
    input [WIDTH-1:0] wdata,
    output logic wfull, rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam AW=$clog2(DEPTH);
    logic [AW:0] wptr, rptr;
    logic [WIDTH-1:0] mem [0:DEPTH-1];
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin wptr<=0; rptr<=0; rdata<=0; end
        else begin
            if (winc && !wfull) mem[wptr[AW-1:0]] <= wdata;
            if (winc && !wfull) wptr <= wptr+1;
            if (rinc && !rempty) begin rdata <= mem[rptr[AW-1:0]]; rptr <= rptr+1; end
        end
    end
    assign wfull = ((wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]));
    assign rempty = (wptr == rptr);
endmodule
