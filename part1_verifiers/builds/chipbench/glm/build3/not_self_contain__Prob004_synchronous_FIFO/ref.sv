module RefModule (
    input wire clk,
    input logic rst_n,
    input logic winc,
    input logic rinc,
    input logic [7:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [7:0] rdata
);
    localparam DEPTH = 16, ADDR = 4;
    logic [ADDR-1:0] wptr, rptr;
    logic [7:0] mem [0:DEPTH-1];
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= 0;
            wfull <= 0;
        end else begin
            if (winc && !wfull) begin
                mem[wptr] <= wdata;
                wptr <= wptr + 1;
            end
            wfull <= (wptr + (winc && !wfull)) == rptr;
        end
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rptr <= 0;
            rempty <= 1;
            rdata <= 0;
        end else begin
            if (rinc && !rempty) begin
                rdata <= mem[rptr];
                rptr <= rptr + 1;
            end
            rempty <= (rptr == wptr);
        end
    end
endmodule

