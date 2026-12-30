`timescale 1 ps/1 ps
// Reference: MIPS CP0 register file (OpenMIPS style), synchronous active-high reset.
//  * count_o increments every cycle (a COUNT write replaces the increment)
//  * timer_int_o is a sticky register: set at an edge where compare_o!=0 && count_o==compare_o
//    (values before the edge), cleared by a COMPARE write
//  * cause_o[15:10] (IP7..IP2) <= int_i every cycle
//  * exceptions 0x1/0x8/0xa/0xc/0xd: EXL=status[1]<=1, ExcCode=cause[6:2]; EPC/BD updated
//    (for codes other than 0x1 only while EXL==0); ERET (0xe) clears EXL
//  * data_o: combinational read, 0 while rst=1; unlisted read addresses -> X (don't care)
//  * CAUSE writes update cause[9:8], cause[22], cause[23] (MIPS writable bits; the testbench
//    does not rely on this because the specification does not name the bits)
module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire        we_i,
    input  wire [4:0]  waddr_i,
    input  wire [4:0]  raddr_i,
    input  wire [31:0] data_i,
    input  wire [31:0] excepttype_i,
    input  wire [5:0]  int_i,
    input  wire [31:0] current_inst_addr_i,
    input  wire        is_in_delayslot_i,
    output logic [31:0] data_o,
    output logic [31:0] count_o,
    output logic [31:0] compare_o,
    output logic [31:0] status_o,
    output logic [31:0] cause_o,
    output logic [31:0] epc_o,
    output logic [31:0] config_o,
    output logic [31:0] prid_o,
    output logic        timer_int_o
);
    localparam logic [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                           R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    task automatic take_exception(input logic [4:0] code, input bit always_epc);
        if (always_epc || status_o[1] == 1'b0) begin
            if (is_in_delayslot_i) begin
                epc_o     <= current_inst_addr_i - 32'd4;
                cause_o[31] <= 1'b1;
            end else begin
                epc_o     <= current_inst_addr_i;
                cause_o[31] <= 1'b0;
            end
        end
        status_o[1]  <= 1'b1;
        cause_o[6:2] <= code;
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o       <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o <= data_i;
                    R_CAUSE:   begin
                                   cause_o[9:8] <= data_i[9:8];
                                   cause_o[23]  <= data_i[23];
                                   cause_o[22]  <= data_i[22];
                               end
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h0000_0001: take_exception(5'd0,  1'b1);
                32'h0000_0008: take_exception(5'd8,  1'b0);
                32'h0000_000a: take_exception(5'd10, 1'b0);
                32'h0000_000d: take_exception(5'd13, 1'b0);
                32'h0000_000c: take_exception(5'd12, 1'b0);
                32'h0000_000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    always @* begin
        if (rst) data_o = 32'd0;
        else case (raddr_i)
            R_COUNT:   data_o = count_o;
            R_COMPARE: data_o = compare_o;
            R_STATUS:  data_o = status_o;
            R_CAUSE:   data_o = cause_o;
            R_EPC:     data_o = epc_o;
            R_PRID:    data_o = prid_o;
            R_CONFIG:  data_o = config_o;
            default:   data_o = 32'bx;
        endcase
    end
endmodule
