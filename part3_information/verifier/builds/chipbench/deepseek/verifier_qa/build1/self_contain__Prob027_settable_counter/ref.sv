module RefModule(
    input clk,
    input rst_n,
    input set,
    input [3:0] set_num,
    output reg zero,
    output reg [3:0] number
);
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin cnt <= 0; number <= 0; zero <= 0; end
        else begin
            if (set) cnt <= set_num;
            else cnt <= cnt + 1'b1;
            number <= cnt;
            zero <= (cnt == 4'd0);
        end
    end
endmodule
