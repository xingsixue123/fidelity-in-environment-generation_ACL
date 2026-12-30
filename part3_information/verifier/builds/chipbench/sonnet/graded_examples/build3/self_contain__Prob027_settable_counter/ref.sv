// Reference model: hexadecimal settable counter; number/zero are a one-cycle-delayed copy of the internal count
module RefModule (
    input        clk,
    input        rst_n,
    input        set,
    input  [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] cnt;   // internal counter
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt    <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            number <= cnt;
            zero   <= (cnt == 4'd0);
            if (set) cnt <= set_num;
            else     cnt <= cnt + 4'd1;
        end
    end
endmodule
