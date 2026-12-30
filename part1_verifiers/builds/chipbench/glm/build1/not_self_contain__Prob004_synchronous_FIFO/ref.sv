module RefModule #(parameter DEPTH=16, parameter WIDTH=8)(
    input  logic clk,
    input  logic rst_n,
    input  logic winc,
    input  logic rinc,
    input  logic [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);
    logic [ADDR_W:0] rptr, wptr;
    logic [WIDTH-1:0] mem [0:DEPTH-1];
    assign rempty = (wptr == rptr);
    assign wfull = ((wptr[ADDR_W] != rptr[ADDR_W]) && (wptr[ADDR_W-1:0] == rptr[ADDR_W-1:0]));
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin wptr <= 0; rptr <= 0; rdata <= 0; end
        else begin
            if (winc && !wfull) mem[wptr[ADDR_W-1:0]] <= wdata;
            if (rinc && !rempty) begin rdata <= mem[rptr[ADDR_W-1:0]]; rptr <= rptr + 1; end
            if (winc && !wfull) wptr <= wptr + 1;
        end
    end
endmodule
