module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    // Moore FSM detecting "0110" in the stream of valid bits (no overlap between detections)
    localparam [2:0] S_IDLE = 3'd0,   // no useful prefix
                     S_0    = 3'd1,   // "0"
                     S_01   = 3'd2,   // "01"
                     S_011  = 3'd3,   // "011"
                     S_ACC  = 3'd4;   // accept state: "0110" has just been registered

    reg [2:0] state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE;
        end else if (!data_valid) begin
            // invalid data is ignored; only the accept state is left (one-cycle pulse, restart)
            if (state == S_ACC) state <= S_IDLE;
        end else begin
            case (state)
                S_IDLE:  state <= data ? S_IDLE : S_0;
                S_0:     state <= data ? S_01   : S_0;
                S_01:    state <= data ? S_011  : S_0;
                S_011:   state <= data ? S_IDLE : S_ACC;
                S_ACC:   state <= data ? S_IDLE : S_0;   // detections do not overlap: fresh start
                default: state <= S_IDLE;
            endcase
        end
    end

    assign match = (state == S_ACC);
endmodule
