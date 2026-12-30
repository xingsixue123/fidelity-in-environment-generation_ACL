`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: Moore FSM detecting 0110 in the valid bits (data_valid=1), non-overlapping.
// Accept state -> match=1 for one cycle; in the accept cycle a valid bit starts a new search
// (0 -> "0", 1 -> idle) and an invalid cycle restarts from scratch.  match=0 while rst_n=0.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 3'd0, G0 = 3'd1, G01 = 3'd2, G011 = 3'd3, HIT = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else case (st)
            IDLE: if (data_valid) st <= data ? IDLE : G0;
            G0:   if (data_valid) st <= data ? G01  : G0;
            G01:  if (data_valid) st <= data ? G011 : G0;
            G011: if (data_valid) st <= data ? IDLE : HIT;
            HIT:  st <= !data_valid ? IDLE : (data ? IDLE : G0);
            default: st <= IDLE;
        endcase
    end
    assign match = rst_n && (st == HIT);
endmodule
