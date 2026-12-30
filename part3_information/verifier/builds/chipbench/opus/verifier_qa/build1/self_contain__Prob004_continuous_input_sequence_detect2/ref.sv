// Reference: Moore FSM detecting 0110 in the valid data (data_valid=0 cycles ignored).
// match is high in the state after the final valid 0. From the match state a valid 0 starts the
// next sequence, a valid 1 or data_valid=0 restarts from scratch. Async active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam IDLE = 3'd0, S0 = 3'd1, S01 = 3'd2, S011 = 3'd3, S0110 = 3'd4;
    reg [2:0] st, nx;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else        st <= nx;
    end
    always @(*) begin
        case (st)
            IDLE:    nx = !data_valid ? IDLE : (data ? IDLE : S0);
            S0:      nx = !data_valid ? S0   : (data ? S01  : S0);
            S01:     nx = !data_valid ? S01  : (data ? S011 : S0);
            S011:    nx = !data_valid ? S011 : (data ? IDLE : S0110);
            S0110:   nx = !data_valid ? IDLE : (data ? IDLE : S0);
            default: nx = IDLE;
        endcase
    end
    assign match = (st == S0110);
endmodule
