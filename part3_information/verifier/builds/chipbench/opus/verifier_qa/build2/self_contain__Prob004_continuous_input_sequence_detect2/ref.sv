`default_nettype wire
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
        if (!data_valid) begin
            nstate = (state == S0110) ? IDLE : state;
        end else begin
            case (state)
                IDLE:  nstate = data ? IDLE : S0;
                S0:    nstate = data ? S01  : S0;
                S01:   nstate = data ? S011 : S0;
                S011:  nstate = data ? IDLE : S0110;
                S0110: nstate = data ? IDLE : S0;     // final 0 is not reused
                default: nstate = IDLE;
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= nstate;
    end

    assign match = rst_n & (state == S0110);
endmodule
