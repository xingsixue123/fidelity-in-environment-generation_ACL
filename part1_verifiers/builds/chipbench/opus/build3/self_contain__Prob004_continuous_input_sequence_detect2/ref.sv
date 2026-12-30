// Reference model: Moore detector of 0110 on the valid bits (data_valid=1); invalid cycles are ignored.
// States: IDLE, "0", "01", "011", ACCEPT. match = (state == ACCEPT) and 0 while rst_n is low.
// ACCEPT lasts one cycle; from ACCEPT a valid 0 starts a new "0" (no overlap), a valid 1 or an
// invalid cycle restarts from IDLE.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 3'd0, S0 = 3'd1, S01 = 3'd2, S011 = 3'd3, ACC = 3'd4;
    reg [2:0] state, next;

    always @(*) begin
        next = state;
        if (data_valid) begin
            case (state)
                IDLE: next = data ? IDLE : S0;
                S0:   next = data ? S01  : S0;
                S01:  next = data ? S011 : S0;
                S011: next = data ? IDLE : ACC;
                ACC:  next = data ? IDLE : S0;
                default: next = IDLE;
            endcase
        end else if (state == ACC) begin
            next = IDLE;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= next;
    end

    assign match = rst_n && (state == ACC);
endmodule
