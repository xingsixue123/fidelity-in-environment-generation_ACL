// Reference: Moore FSM detecting 0110 over the valid bits only. Accept state is entered on the
// edge that registers the final valid 0; match = (state == ACCEPT) and 0 while rst_n is low.
// From ACCEPT the machine behaves like IDLE (non-overlapping; invalid cycle restarts from scratch).
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam IDLE = 3'd0, S0 = 3'd1, S01 = 3'd2, S011 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else case (st)
            S0:      if (data_valid) st <= data ? S01  : S0;
            S01:     if (data_valid) st <= data ? S011 : S0;
            S011:    if (data_valid) st <= data ? IDLE : ACC;
            default: st <= (data_valid && !data) ? S0 : IDLE;   // IDLE and ACC
        endcase
    end
    assign match = rst_n & (st == ACC);
endmodule
