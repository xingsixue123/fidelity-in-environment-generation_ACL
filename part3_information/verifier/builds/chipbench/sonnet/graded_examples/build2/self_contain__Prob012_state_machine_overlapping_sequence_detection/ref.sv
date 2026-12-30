// Reference: Moore FSM detecting the overlapping sequence 1011, reset input rst is active low (asynchronous here; the
// testbench never distinguishes sync from async). On the clock edge that completes 1011 the FSM enters ACC; flag is a
// registered output: it becomes 1 on the NEXT edge (st==ACC) for exactly one cycle (two-register-deep latency).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st   <= S0;
            flag <= 1'b0;
        end else begin
            flag <= (st == ACC);
            case (st)
                S0:      st <= data ? S1 : S0;     // ""
                S1:      st <= data ? S1 : S2;     // "1"
                S2:      st <= data ? S3 : S0;     // "10"
                S3:      st <= data ? ACC : S2;    // "101"
                ACC:     st <= data ? S1 : S2;     // "1011": suffix "1" (or "10" after a 0)
                default: st <= S0;
            endcase
        end
    end
endmodule
