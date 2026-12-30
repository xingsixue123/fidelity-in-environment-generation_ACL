`timescale 1 ps/1 ps
// Reference: Moore FSM detecting 0110 on the valid bits (data_valid=0 bits are ignored).
// Accept state ACC (match=1 while in it, 0 whenever rst_n=0). From ACC the next bit starts a new
// detection (no overlap): valid 0 -> S0, valid 1 -> IDLE, data_valid=0 -> IDLE (restart).
module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
);
    localparam logic [2:0] IDLE = 3'd0, S0 = 3'd1, S01 = 3'd2, S011 = 3'd3, ACC = 3'd4;
    reg [2:0] state, nstate;

    always @* begin
        nstate = state;
        if (state == ACC)
            nstate = !data_valid ? IDLE : (data ? IDLE : S0);
        else if (data_valid) begin
            case (state)
                IDLE:    nstate = data ? IDLE : S0;
                S0:      nstate = data ? S01  : S0;
                S01:     nstate = data ? S011 : S0;
                default: nstate = data ? IDLE : ACC;   // S011
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= nstate;
    end

    assign match = rst_n && (state == ACC);
endmodule
