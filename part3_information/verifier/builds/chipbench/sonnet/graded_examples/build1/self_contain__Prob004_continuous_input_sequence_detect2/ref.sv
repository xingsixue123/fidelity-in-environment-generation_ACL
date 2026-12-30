`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    // Moore FSM over the VALID bits only; ACC is the dedicated accept state for "0110".
    // S1 = "0", S2 = "01", S3 = "011".  Invalid cycles (data_valid = 0) leave the state unchanged,
    // except in ACC: match lasts exactly one cycle, then detection restarts from scratch (detections do not overlap).
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            st <= S0;
        else if (st == ACC) begin
            if (data_valid && !data) st <= S1;      // restart from scratch: this 0 may begin a new sequence
            else                     st <= S0;
        end else if (data_valid) begin
            case (st)
                S0:      st <= data ? S0 : S1;
                S1:      st <= data ? S2 : S1;
                S2:      st <= data ? S3 : S1;
                S3:      st <= data ? S0 : ACC;
                default: st <= S0;
            endcase
        end
    end

    // Moore output: depends on the current state only (0 while rst_n is low)
    assign match = rst_n & (st == ACC);
endmodule
