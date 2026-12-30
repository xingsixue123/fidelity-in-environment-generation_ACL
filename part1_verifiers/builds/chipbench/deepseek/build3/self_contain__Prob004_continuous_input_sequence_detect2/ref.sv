module RefModule(
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output reg  match
);
    localparam [2:0] IDLE=3'd0, S0=3'd1, S01=3'd2, S011=3'd3, ACCEPT=3'd4;
    reg [2:0] state;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (data_valid) state <= data ? IDLE : S0;
                S0:   if (data_valid) state <= data ? S01 : S0;
                S01:  if (data_valid) state <= data ? S011 : S0;
                S011: if (data_valid) state <= data ? IDLE : ACCEPT;
                ACCEPT: begin
                    if (!data_valid) state <= IDLE;
                    else state <= data ? IDLE : S0;
                end
                default: state <= IDLE;
            endcase
        end
    end
    always @* match = rst_n && (state == ACCEPT);
endmodule
