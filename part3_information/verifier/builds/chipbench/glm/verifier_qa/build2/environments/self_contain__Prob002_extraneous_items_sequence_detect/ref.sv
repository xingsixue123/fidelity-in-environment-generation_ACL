module RefModule(input clk, input rst_n, input a, output match);
reg [8:0] shift;
reg front_ok, back_ok;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        shift <= 9'd0; front_ok <= 1'b0; back_ok <= 1'b0;
    end else begin
        shift <= {shift[7:0], a};
        front_ok <= (shift[7:5] == 3'b011);
        back_ok <= ({shift[1:0], a} == 3'b110);
    end
end
assign match = front_ok && back_ok;
endmodule
