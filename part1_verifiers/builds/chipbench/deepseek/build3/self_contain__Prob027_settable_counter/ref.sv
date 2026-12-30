module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire       set,
    input  wire [3:0] set_num,
    output reg        zero,
    output reg  [3:0] number
);
    reg [3:0] count;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 4'd0; number <= 4'd0; zero <= 1'b0;
        end else begin
            if (set) count <= set_num;
            else count <= count + 4'd1;
            number <= count;
            zero <= (count == 4'd0);
        end
    end
endmodule
