module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    // Moore detector for 1011 with overlap. IDLE / "1" / "10" / "101" / ACCEPT ("1011").
    localparam [2:0] IDLE = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st   <= IDLE;
            flag <= 1'b0;
        end else begin
            flag <= (st == ACC);          // registered: one cycle after entering ACC
            case (st)
                IDLE:    st <= data ? S1   : IDLE;
                S1:      st <= data ? S1   : S10;
                S10:     st <= data ? S101 : IDLE;
                S101:    st <= data ? ACC  : S10;
                ACC:     st <= data ? S1   : S10;   // "1011"+1 -> "1", "1011"+0 -> "10"
                default: st <= IDLE;
            endcase
        end
    end
endmodule
