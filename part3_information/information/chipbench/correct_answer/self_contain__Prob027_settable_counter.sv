module TopModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       set,
    input  wire [3:0] set_num,
    output reg        zero,
    output reg  [3:0] number
);
    reg [3:0] cnt;   // internal count register

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt    <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            // internal count: increment, or load set_num when set is active
            cnt    <= set ? set_num : cnt + 4'd1;
            // output registers follow the internal count by one clock
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
