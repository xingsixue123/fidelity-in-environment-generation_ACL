module RefModule(
    input clk,
    input rst_n,
    input a,
    output reg match
);
    reg [8:0] sh;
    reg m1, m2;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sh <= 9'd0; m1 <= 0; m2 <= 0; match <= 0;
        end else begin
            sh <= {sh[7:0], a};
            m1 <= (sh[8:6] == 3'b011);
            m2 <= (sh[2:0] == 3'b110);
            match <= m1 & m2;
        end
    end
endmodule
