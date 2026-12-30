// Reference model: Moore FSM detecting "0110" in the stream of VALID bits (data_valid=1), non-overlapping.
// States: S0 idle, S1 "0", S2 "01", S3 "011", S4 accept ("0110" just seen).
// match = (state == S4) and is forced to 0 while rst_n is low. In the accept cycle data_valid=0 sends the FSM
// back to S0; data_valid=1 treats the presented bit as the first bit of a fresh search (no overlapping).
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, nxt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else        state <= nxt;
    end
    always @(*) begin
        nxt = state;
        case (state)
            S0: if (data_valid) nxt = data ? S0 : S1;
            S1: if (data_valid) nxt = data ? S2 : S1;
            S2: if (data_valid) nxt = data ? S3 : S1;
            S3: if (data_valid) nxt = data ? S0 : S4;
            S4: nxt = !data_valid ? S0 : (data ? S0 : S1);
            default: nxt = S0;
        endcase
    end
    assign match = rst_n && (state == S4);
endmodule
