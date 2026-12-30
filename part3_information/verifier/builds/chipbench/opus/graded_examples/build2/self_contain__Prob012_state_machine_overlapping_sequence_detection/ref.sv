module RefModule (
    input      clk,
    input      rst,    // active low
    input      data,
    output reg flag
);
    // Moore FSM for "1011" with overlap; flag is registered from the accept state
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
    reg [2:0] st;

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st   <= S0;
            flag <= 1'b0;
        end else begin
            flag <= (st == ACC);
            case (st)
                S0:      st <= data ? S1  : S0;
                S1:      st <= data ? S1  : S2;
                S2:      st <= data ? S3  : S0;
                S3:      st <= data ? ACC : S2;
                ACC:     st <= data ? S1  : S2;
                default: st <= S0;
            endcase
        end
    end
endmodule
