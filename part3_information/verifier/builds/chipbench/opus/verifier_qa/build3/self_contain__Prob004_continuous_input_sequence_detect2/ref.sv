// Reference: Moore detector for 0110 on valid data (data_valid=1).
// match is 1 in the accept state (cycle after the final valid 0 is registered).
// From the accept state: valid 0 -> "0" state, valid 1 or invalid -> start.
// Invalid data elsewhere is ignored (state holds). Async active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 3'd0, S0 = 3'd1, S01 = 3'd2, S011 = 3'd3, S0110 = 3'd4;
    reg [2:0] state, nstate;

    always @(*) begin
        nstate = state;
        case (state)
            IDLE:  if (data_valid) nstate = data ? IDLE : S0;
            S0:    if (data_valid) nstate = data ? S01  : S0;
            S01:   if (data_valid) nstate = data ? S011 : S0;
            S011:  if (data_valid) nstate = data ? IDLE : S0110;
            S0110: nstate = (data_valid && !data) ? S0 : IDLE;
            default: nstate = IDLE;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= nstate;
    end

    assign match = rst_n && (state == S0110);
endmodule
